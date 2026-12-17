"""add saved_places table

Revision ID: 0008
Revises: 0007
Create Date: 2026-12-18 01:50:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '0008'
down_revision: Union[str, Sequence[str], None] = '0007'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table(
        'saved_places',
        sa.Column('id', sa.Uuid(), nullable=False),
        sa.Column('user_id', sa.Uuid(), nullable=False),
        sa.Column('place_key', sa.String(length=80), nullable=False),
        sa.Column('place_id', sa.String(length=600), nullable=True),
        sa.Column('name', sa.String(length=200), nullable=False),
        sa.Column('category', sa.String(length=20), nullable=False),
        sa.Column('lat', sa.Float(), nullable=False),
        sa.Column('lon', sa.Float(), nullable=False),
        sa.Column('address', sa.String(length=300), nullable=True),
        sa.Column('city', sa.String(length=120), nullable=True),
        sa.Column('collection', sa.String(length=60), nullable=True),
        sa.Column('note', sa.Text(), nullable=True),
        sa.Column('source', sa.String(length=20), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.CheckConstraint(
            "category IN ('food','sights','stays','nature','temples','shopping','transport','other')",
            name=op.f('ck_saved_places_category_valid'),
        ),
        sa.CheckConstraint(
            "source IN ('explore','plan','trip','manual')",
            name=op.f('ck_saved_places_source_valid'),
        ),
        sa.ForeignKeyConstraint(['user_id'], ['profiles.id'], name=op.f('fk_saved_places_user_id_profiles'), ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id', name=op.f('pk_saved_places')),
        sa.UniqueConstraint('user_id', 'place_key', name='uq_saved_places_user_place_key'),
    )
    op.create_index(op.f('ix_saved_places_user_id'), 'saved_places', ['user_id'], unique=False)
    op.create_index('ix_saved_places_user_city', 'saved_places', ['user_id', 'city'], unique=False)
    op.create_index('ix_saved_places_user_collection', 'saved_places', ['user_id', 'collection'], unique=False)

    connection = op.get_bind()
    if connection.dialect.name == 'postgresql':
        op.execute('ALTER TABLE saved_places ENABLE ROW LEVEL SECURITY')


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_index('ix_saved_places_user_collection', table_name='saved_places')
    op.drop_index('ix_saved_places_user_city', table_name='saved_places')
    op.drop_index(op.f('ix_saved_places_user_id'), table_name='saved_places')
    op.drop_table('saved_places')
