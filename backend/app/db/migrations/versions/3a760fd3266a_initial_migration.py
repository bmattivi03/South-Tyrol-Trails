"""Initial migration

Revision ID: 3a760fd3266a
Revises:
Create Date: 2026-04-15 11:27:57.423998

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql
import geoalchemy2
from pgvector.sqlalchemy import Vector

# revision identifiers, used by Alembic.
revision: str = '3a760fd3266a'
down_revision: Union[str, Sequence[str], None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Enable required extensions (idempotent)
    op.execute("CREATE EXTENSION IF NOT EXISTS postgis")
    op.execute("CREATE EXTENSION IF NOT EXISTS vector")

    # --- activity ---
    op.create_table(
        'activity',
        sa.Column('id', sa.String(), nullable=False),
        sa.Column('kind', sa.String(), nullable=False),
        sa.Column('source', sa.String(), nullable=False),
        sa.Column('title', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column('description', postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column('length_km', sa.Float(), nullable=True),
        sa.Column('difficulty', sa.String(), nullable=True),
        sa.Column('elevation_gain', sa.Float(), nullable=True),
        sa.Column(
            'geom',
            geoalchemy2.types.Geometry(geometry_type='LINESTRING', srid=4326, spatial_index=False),
            nullable=False,
        ),
        sa.Column(
            'geom_simplified',
            geoalchemy2.types.Geometry(geometry_type='LINESTRING', srid=4326, spatial_index=False),
            nullable=True,
        ),
        sa.Column('cities', sa.ARRAY(sa.String()), nullable=True),
        sa.Column('tags', sa.ARRAY(sa.String()), nullable=True),
        sa.Column('raw', postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column(
            'fetched_at',
            sa.DateTime(timezone=True),
            server_default=sa.text('now()'),
            nullable=False,
        ),
        sa.Column('embedding', Vector(1536), nullable=True),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('idx_activity_geom', 'activity', ['geom'], postgresql_using='gist')
    op.create_index('idx_activity_geom_simplified', 'activity', ['geom_simplified'], postgresql_using='gist')
    op.create_index('ix_activity_kind', 'activity', ['kind'])
    op.create_index('ix_activity_tags', 'activity', ['tags'], postgresql_using='gin')

    # --- poi ---
    op.create_table(
        'poi',
        sa.Column('id', sa.String(), nullable=False),
        sa.Column('category', sa.String(), nullable=False),
        sa.Column('title', postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column(
            'geom',
            geoalchemy2.types.Geometry(geometry_type='POINT', srid=4326, spatial_index=False),
            nullable=False,
        ),
        sa.Column('tags', sa.ARRAY(sa.String()), nullable=True),
        sa.Column('contact', postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column('raw', postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column(
            'fetched_at',
            sa.DateTime(timezone=True),
            server_default=sa.text('now()'),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('idx_poi_geom', 'poi', ['geom'], postgresql_using='gist')
    op.create_index('ix_poi_category', 'poi', ['category'])

    # --- activity_poi (junction) ---
    op.create_table(
        'activity_poi',
        sa.Column('activity_id', sa.String(), nullable=False),
        sa.Column('poi_id', sa.String(), nullable=False),
        sa.Column('distance_m', sa.Float(), nullable=False),
        sa.ForeignKeyConstraint(['activity_id'], ['activity.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['poi_id'], ['poi.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('activity_id', 'poi_id'),
    )
    op.create_index('ix_activity_poi_activity_id', 'activity_poi', ['activity_id'])

    # --- app_user ---
    op.create_table(
        'app_user',
        sa.Column('id', sa.UUID(), nullable=False),
        sa.Column('email', sa.String(), nullable=False),
        sa.Column('hashed_password', sa.String(), nullable=False),
        sa.Column('is_active', sa.Boolean(), server_default=sa.text('true'), nullable=False),
        sa.Column('is_superuser', sa.Boolean(), server_default=sa.text('false'), nullable=False),
        sa.Column('is_verified', sa.Boolean(), server_default=sa.text('false'), nullable=False),
        sa.Column('oauth_provider', sa.String(), nullable=True),
        sa.Column('locale', sa.String(), nullable=True),
        sa.Column(
            'created_at',
            sa.DateTime(timezone=True),
            server_default=sa.text('now()'),
            nullable=True,
        ),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_app_user_email', 'app_user', ['email'], unique=True)

    # --- saved_activity ---
    op.create_table(
        'saved_activity',
        sa.Column('user_id', sa.UUID(), nullable=False),
        sa.Column('activity_id', sa.String(), nullable=False),
        sa.Column(
            'saved_at',
            sa.DateTime(timezone=True),
            server_default=sa.text('now()'),
            nullable=True,
        ),
        sa.ForeignKeyConstraint(['user_id'], ['app_user.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['activity_id'], ['activity.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('user_id', 'activity_id'),
    )

    # --- saved_route ---
    op.create_table(
        'saved_route',
        sa.Column('id', sa.UUID(), nullable=False),
        sa.Column('user_id', sa.UUID(), nullable=False),
        sa.Column('name', sa.String(), nullable=True),
        sa.Column(
            'geom',
            geoalchemy2.types.Geometry(geometry_type='LINESTRING', srid=4326, spatial_index=False),
            nullable=True,
        ),
        sa.Column('metadata', postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column(
            'created_at',
            sa.DateTime(timezone=True),
            server_default=sa.text('now()'),
            nullable=True,
        ),
        sa.ForeignKeyConstraint(['user_id'], ['app_user.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
    )


def downgrade() -> None:
    op.drop_table('saved_route')
    op.drop_table('saved_activity')
    op.drop_index('ix_app_user_email', table_name='app_user')
    op.drop_table('app_user')
    op.drop_index('ix_activity_poi_activity_id', table_name='activity_poi')
    op.drop_table('activity_poi')
    op.drop_index('ix_poi_category', table_name='poi')
    op.drop_index('idx_poi_geom', table_name='poi')
    op.drop_table('poi')
    op.drop_index('ix_activity_tags', table_name='activity')
    op.drop_index('ix_activity_kind', table_name='activity')
    op.drop_index('idx_activity_geom_simplified', table_name='activity')
    op.drop_index('idx_activity_geom', table_name='activity')
    op.drop_table('activity')
