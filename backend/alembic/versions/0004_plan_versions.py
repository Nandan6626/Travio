"""add planning_versions table and edit message kind

Revision ID: 0004
Revises: 0003
Create Date: 2026-12-17 01:15:00.000000

"""
from typing import Sequence, Union
import uuid

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '0004'
down_revision: Union[str, Sequence[str], None] = '0003'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def backfill_initial_versions(connection: sa.Connection) -> int:
    """Insert version rows for existing sessions with snapshots that lack versions."""
    sessions_tbl = sa.table(
        'planning_sessions',
        sa.column('id', sa.Uuid()),
        sa.column('snapshot', sa.JSON()),
        sa.column('snapshot_version', sa.Integer()),
        sa.column('created_at', sa.DateTime(timezone=True)),
    )
    versions_tbl = sa.table(
        'planning_versions',
        sa.column('id', sa.Uuid()),
        sa.column('session_id', sa.Uuid()),
        sa.column('version', sa.Integer()),
        sa.column('parent_version', sa.Integer()),
        sa.column('source', sa.String(length=10)),
        sa.column('instruction', sa.Text()),
        sa.column('summary', sa.String(length=500)),
        sa.column('snapshot', sa.JSON()),
        sa.column('created_at', sa.DateTime(timezone=True)),
    )

    existing_sessions_subq = sa.select(versions_tbl.c.session_id)
    rows = connection.execute(
        sa.select(
            sessions_tbl.c.id,
            sessions_tbl.c.snapshot,
            sessions_tbl.c.snapshot_version,
            sessions_tbl.c.created_at,
        ).where(
            sessions_tbl.c.snapshot.is_not(None),
            ~sessions_tbl.c.id.in_(existing_sessions_subq),
        )
    ).fetchall()

    inserted = 0
    for row in rows:
        if not row.snapshot or not isinstance(row.snapshot, dict):
            continue
        version_num = (
            row.snapshot_version
            if row.snapshot_version is not None and row.snapshot_version >= 1
            else 1
        )
        connection.execute(
            versions_tbl.insert().values(
                id=uuid.uuid4(),
                session_id=row.id,
                version=version_num,
                parent_version=None,
                source='initial',
                instruction=None,
                summary=None,
                snapshot=row.snapshot,
                created_at=row.created_at,
            )
        )
        inserted += 1
    return inserted


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table(
        'planning_versions',
        sa.Column('id', sa.Uuid(), nullable=False),
        sa.Column('session_id', sa.Uuid(), nullable=False),
        sa.Column('version', sa.Integer(), nullable=False),
        sa.Column('parent_version', sa.Integer(), nullable=True),
        sa.Column('source', sa.String(length=10), nullable=False),
        sa.Column('instruction', sa.Text(), nullable=True),
        sa.Column('summary', sa.String(length=500), nullable=True),
        sa.Column('snapshot', sa.JSON(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.CheckConstraint("source IN ('initial','edit','undo')", name=op.f('ck_planning_versions_source_valid')),
        sa.CheckConstraint('version >= 1', name=op.f('ck_planning_versions_version_positive')),
        sa.ForeignKeyConstraint(['session_id'], ['planning_sessions.id'], name=op.f('fk_planning_versions_session_id_planning_sessions'), ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id', name=op.f('pk_planning_versions')),
        sa.UniqueConstraint('session_id', 'version', name='uq_planning_versions_session_version'),
    )
    op.create_index(op.f('ix_planning_versions_session_id'), 'planning_versions', ['session_id'], unique=False)

    with op.batch_alter_table('planning_messages') as batch_op:
        batch_op.drop_constraint(op.f('ck_planning_messages_kind_valid'), type_='check')
        batch_op.create_check_constraint(
            op.f('ck_planning_messages_kind_valid'),
            "kind IN ('prompt','question','answer','note','error','edit')",
        )

    connection = op.get_bind()
    backfill_initial_versions(connection)

    if connection.dialect.name == 'postgresql':
        op.execute('ALTER TABLE planning_versions ENABLE ROW LEVEL SECURITY')


def downgrade() -> None:
    """Downgrade schema."""
    op.execute(sa.text("UPDATE planning_messages SET kind = 'answer' WHERE kind = 'edit'"))

    with op.batch_alter_table('planning_messages') as batch_op:
        batch_op.drop_constraint(op.f('ck_planning_messages_kind_valid'), type_='check')
        batch_op.create_check_constraint(
            op.f('ck_planning_messages_kind_valid'),
            "kind IN ('prompt','question','answer','note','error')",
        )

    op.drop_index(op.f('ix_planning_versions_session_id'), table_name='planning_versions')
    op.drop_table('planning_versions')
