"""add trip_flights and trip_stays tables

Revision ID: 0005
Revises: 0004
Create Date: 2026-12-18 01:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '0005'
down_revision: Union[str, Sequence[str], None] = '0004'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table(
        'trip_flights',
        sa.Column('id', sa.Uuid(), nullable=False),
        sa.Column('trip_id', sa.Uuid(), nullable=False),
        sa.Column('offer_id', sa.String(length=120), nullable=False),
        sa.Column('live_mode', sa.Boolean(), server_default=sa.false(), nullable=False),
        sa.Column('owner_name', sa.String(length=120), nullable=False),
        sa.Column('owner_iata', sa.String(length=8), nullable=True),
        sa.Column('total_amount', sa.String(length=24), nullable=False),
        sa.Column('total_currency', sa.String(length=8), nullable=False),
        sa.Column('expires_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('last_checked_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('available', sa.Boolean(), server_default=sa.true(), nullable=False),
        sa.Column('departure_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('return_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('snapshot_json', sa.JSON(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(['trip_id'], ['trips.id'], name=op.f('fk_trip_flights_trip_id_trips'), ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id', name=op.f('pk_trip_flights')),
        sa.UniqueConstraint('trip_id', 'offer_id', name='uq_trip_flights_trip_offer'),
    )
    op.create_index(op.f('ix_trip_flights_trip_id'), 'trip_flights', ['trip_id'], unique=False)

    op.create_table(
        'trip_stays',
        sa.Column('id', sa.Uuid(), nullable=False),
        sa.Column('trip_id', sa.Uuid(), nullable=False),
        sa.Column('name', sa.String(length=200), nullable=False),
        sa.Column('address', sa.String(length=300), nullable=True),
        sa.Column('place_id', sa.String(length=160), nullable=True),
        sa.Column('lat', sa.Float(), nullable=True),
        sa.Column('lon', sa.Float(), nullable=True),
        sa.Column('check_in', sa.Date(), nullable=False),
        sa.Column('check_out', sa.Date(), nullable=False),
        sa.Column('price_total', sa.Float(), nullable=True),
        sa.Column('currency', sa.String(length=8), server_default='INR', nullable=False),
        sa.Column('notes', sa.Text(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.CheckConstraint('check_out > check_in', name=op.f('ck_trip_stays_check_out_after_in')),
        sa.ForeignKeyConstraint(['trip_id'], ['trips.id'], name=op.f('fk_trip_stays_trip_id_trips'), ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id', name=op.f('pk_trip_stays')),
    )
    op.create_index(op.f('ix_trip_stays_trip_id'), 'trip_stays', ['trip_id'], unique=False)

    connection = op.get_bind()
    if connection.dialect.name == 'postgresql':
        op.execute('ALTER TABLE trip_flights ENABLE ROW LEVEL SECURITY')
        op.execute('ALTER TABLE trip_stays ENABLE ROW LEVEL SECURITY')


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_index(op.f('ix_trip_stays_trip_id'), table_name='trip_stays')
    op.drop_table('trip_stays')
    op.drop_index(op.f('ix_trip_flights_trip_id'), table_name='trip_flights')
    op.drop_table('trip_flights')
