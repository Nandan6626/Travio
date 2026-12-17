"""add trip_expenses table and trips.budget_limit

Revision ID: 0006
Revises: 0005
Create Date: 2026-12-18 01:20:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '0006'
down_revision: Union[str, Sequence[str], None] = '0005'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table(
        'trip_expenses',
        sa.Column('id', sa.Uuid(), nullable=False),
        sa.Column('trip_id', sa.Uuid(), nullable=False),
        sa.Column('day_id', sa.Uuid(), nullable=True),
        sa.Column('item_id', sa.Uuid(), nullable=True),
        sa.Column('category', sa.String(length=20), nullable=False),
        sa.Column('title', sa.String(length=120), nullable=False),
        sa.Column('amount', sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column('currency', sa.String(length=3), nullable=False),
        sa.Column('spent_on', sa.Date(), nullable=True),
        sa.Column('paid_by', sa.Uuid(), nullable=True),
        sa.Column('notes', sa.Text(), nullable=True),
        sa.Column('created_by', sa.Uuid(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.CheckConstraint(
            "category IN ('stay','food','transport','flights','activities','shopping','other')",
            name=op.f('ck_trip_expenses_category_valid'),
        ),
        sa.CheckConstraint('amount > 0', name=op.f('ck_trip_expenses_amount_positive')),
        sa.ForeignKeyConstraint(['created_by'], ['profiles.id'], name=op.f('fk_trip_expenses_created_by_profiles'), ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['day_id'], ['trip_days.id'], name=op.f('fk_trip_expenses_day_id_trip_days'), ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['item_id'], ['trip_items.id'], name=op.f('fk_trip_expenses_item_id_trip_items'), ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['paid_by'], ['profiles.id'], name=op.f('fk_trip_expenses_paid_by_profiles'), ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['trip_id'], ['trips.id'], name=op.f('fk_trip_expenses_trip_id_trips'), ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id', name=op.f('pk_trip_expenses')),
    )
    op.create_index(op.f('ix_trip_expenses_trip_id'), 'trip_expenses', ['trip_id'], unique=False)

    with op.batch_alter_table('trips') as batch_op:
        batch_op.add_column(sa.Column('budget_limit', sa.Numeric(precision=12, scale=2), nullable=True))
        batch_op.create_check_constraint(
            op.f('ck_trips_budget_limit_non_negative'),
            'budget_limit IS NULL OR budget_limit >= 0',
        )

    connection = op.get_bind()
    if connection.dialect.name == 'postgresql':
        op.execute('ALTER TABLE trip_expenses ENABLE ROW LEVEL SECURITY')


def downgrade() -> None:
    """Downgrade schema."""
    with op.batch_alter_table('trips') as batch_op:
        batch_op.drop_constraint(op.f('ck_trips_budget_limit_non_negative'), type_='check')
        batch_op.drop_column('budget_limit')

    op.drop_index(op.f('ix_trip_expenses_trip_id'), table_name='trip_expenses')
    op.drop_table('trip_expenses')
