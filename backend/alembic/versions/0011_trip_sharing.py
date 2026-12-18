"""add sharing columns on trips table

Revision ID: 0011
Revises: 0010
Create Date: 2026-12-18 02:45:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '0011'
down_revision: Union[str, Sequence[str], None] = '0010'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column('trips', sa.Column('share_token', sa.String(length=64), nullable=True))
    op.add_column('trips', sa.Column('share_enabled_at', sa.DateTime(timezone=True), nullable=True))
    op.add_column(
        'trips',
        sa.Column(
            'share_show_budget',
            sa.Boolean(),
            nullable=False,
            server_default=sa.false(),
        ),
    )
    op.create_unique_constraint(op.f('uq_trips_share_token'), 'trips', ['share_token'])


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_constraint(op.f('uq_trips_share_token'), 'trips', type_='unique')
    op.drop_column('trips', 'share_show_budget')
    op.drop_column('trips', 'share_enabled_at')
    op.drop_column('trips', 'share_token')
