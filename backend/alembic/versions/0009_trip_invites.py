"""add trip_invites table

Revision ID: 0009
Revises: 0008
Create Date: 2026-12-18 02:10:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '0009'
down_revision: Union[str, Sequence[str], None] = '0008'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table(
        'trip_invites',
        sa.Column('id', sa.Uuid(), nullable=False),
        sa.Column('trip_id', sa.Uuid(), nullable=False),
        sa.Column('created_by', sa.Uuid(), nullable=False),
        sa.Column('role', sa.String(length=10), nullable=False),
        sa.Column('token_hash', sa.String(length=64), nullable=False),
        sa.Column('expires_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('max_uses', sa.Integer(), nullable=False),
        sa.Column('use_count', sa.Integer(), server_default='0', nullable=False),
        sa.Column('revoked_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column('last_used_at', sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            "role IN ('EDITOR','VIEWER')",
            name=op.f('ck_trip_invites_role_valid'),
        ),
        sa.CheckConstraint(
            'max_uses >= 1 AND max_uses <= 50',
            name=op.f('ck_trip_invites_max_uses_range'),
        ),
        sa.CheckConstraint(
            'use_count >= 0',
            name=op.f('ck_trip_invites_use_count_non_negative'),
        ),
        sa.ForeignKeyConstraint(
            ['created_by'],
            ['profiles.id'],
            name=op.f('fk_trip_invites_created_by_profiles'),
            ondelete='CASCADE',
        ),
        sa.ForeignKeyConstraint(
            ['trip_id'],
            ['trips.id'],
            name=op.f('fk_trip_invites_trip_id_trips'),
            ondelete='CASCADE',
        ),
        sa.PrimaryKeyConstraint('id', name=op.f('pk_trip_invites')),
        sa.UniqueConstraint('token_hash', name='uq_trip_invites_token_hash'),
    )
    op.create_index(op.f('ix_trip_invites_trip_id'), 'trip_invites', ['trip_id'], unique=False)

    connection = op.get_bind()
    if connection.dialect.name == 'postgresql':
        op.execute('ALTER TABLE trip_invites ENABLE ROW LEVEL SECURITY')


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_index(op.f('ix_trip_invites_trip_id'), table_name='trip_invites')
    op.drop_table('trip_invites')
