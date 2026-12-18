"""add trip_comments and stop_votes tables

Revision ID: 0010
Revises: 0009
Create Date: 2026-12-18 02:25:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '0010'
down_revision: Union[str, Sequence[str], None] = '0009'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table(
        'trip_comments',
        sa.Column('id', sa.Uuid(), nullable=False),
        sa.Column('trip_id', sa.Uuid(), nullable=False),
        sa.Column('day_id', sa.Uuid(), nullable=True),
        sa.Column('author_id', sa.Uuid(), nullable=False),
        sa.Column('body', sa.Text(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column('edited_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('deleted_at', sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(
            ['author_id'],
            ['profiles.id'],
            name=op.f('fk_trip_comments_author_id_profiles'),
            ondelete='CASCADE',
        ),
        sa.ForeignKeyConstraint(
            ['day_id'],
            ['trip_days.id'],
            name=op.f('fk_trip_comments_day_id_trip_days'),
            ondelete='CASCADE',
        ),
        sa.ForeignKeyConstraint(
            ['trip_id'],
            ['trips.id'],
            name=op.f('fk_trip_comments_trip_id_trips'),
            ondelete='CASCADE',
        ),
        sa.PrimaryKeyConstraint('id', name=op.f('pk_trip_comments')),
    )
    op.create_index(
        'ix_trip_comments_trip_day_created',
        'trip_comments',
        ['trip_id', 'day_id', 'created_at'],
        unique=False,
    )

    op.create_table(
        'stop_votes',
        sa.Column('item_id', sa.Uuid(), nullable=False),
        sa.Column('user_id', sa.Uuid(), nullable=False),
        sa.Column('trip_id', sa.Uuid(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(
            ['item_id'],
            ['trip_items.id'],
            name=op.f('fk_stop_votes_item_id_trip_items'),
            ondelete='CASCADE',
        ),
        sa.ForeignKeyConstraint(
            ['trip_id'],
            ['trips.id'],
            name=op.f('fk_stop_votes_trip_id_trips'),
            ondelete='CASCADE',
        ),
        sa.ForeignKeyConstraint(
            ['user_id'],
            ['profiles.id'],
            name=op.f('fk_stop_votes_user_id_profiles'),
            ondelete='CASCADE',
        ),
        sa.PrimaryKeyConstraint('item_id', 'user_id', name=op.f('pk_stop_votes')),
    )
    op.create_index(op.f('ix_stop_votes_trip_id'), 'stop_votes', ['trip_id'], unique=False)

    connection = op.get_bind()
    if connection.dialect.name == 'postgresql':
        op.execute('ALTER TABLE trip_comments ENABLE ROW LEVEL SECURITY')
        op.execute('ALTER TABLE stop_votes ENABLE ROW LEVEL SECURITY')


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_index(op.f('ix_stop_votes_trip_id'), table_name='stop_votes')
    op.drop_table('stop_votes')
    op.drop_index('ix_trip_comments_trip_day_created', table_name='trip_comments')
    op.drop_table('trip_comments')
