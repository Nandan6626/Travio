"""add travel_profiles table

Revision ID: 0007
Revises: 0006
Create Date: 2026-12-18 01:35:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '0007'
down_revision: Union[str, Sequence[str], None] = '0006'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table(
        'travel_profiles',
        sa.Column('user_id', sa.Uuid(), nullable=False),
        sa.Column('pace', sa.String(length=10), nullable=False),
        sa.Column('interests', sa.JSON(), nullable=False),
        sa.Column('budget_level', sa.String(length=10), nullable=False),
        sa.Column('food_pref', sa.String(length=20), nullable=False),
        sa.Column('travel_with', sa.String(length=10), nullable=False),
        sa.Column('avoid', sa.JSON(), nullable=False),
        sa.Column('completed_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.CheckConstraint("pace IN ('relaxed','balanced','packed')", name=op.f('ck_travel_profiles_pace_valid')),
        sa.CheckConstraint("budget_level IN ('budget','mid','premium')", name=op.f('ck_travel_profiles_budget_level_valid')),
        sa.CheckConstraint("food_pref IN ('any','vegetarian','vegan','jain','non_veg_lover')", name=op.f('ck_travel_profiles_food_pref_valid')),
        sa.CheckConstraint("travel_with IN ('solo','partner','friends','family','kids')", name=op.f('ck_travel_profiles_travel_with_valid')),
        sa.ForeignKeyConstraint(['user_id'], ['profiles.id'], name=op.f('fk_travel_profiles_user_id_profiles'), ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('user_id', name=op.f('pk_travel_profiles')),
    )

    connection = op.get_bind()
    if connection.dialect.name == 'postgresql':
        op.execute('ALTER TABLE travel_profiles ENABLE ROW LEVEL SECURITY')


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_table('travel_profiles')
