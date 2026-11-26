"""Wearable Telemetry and Sports Analytics Architecture (Phases 7 & 8)

Revision ID: e7f8a91b2c3d
Revises: bad8b13dfad9
Create Date: 2026-11-26 20:20:00.000000
"""

from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = 'e7f8a91b2c3d'
down_revision: Union[str, None] = 'bad8b13dfad9'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # 1. Extend wearable_connections with OAuth lifecycle columns
    op.add_column('wearable_connections', sa.Column('token_expires_at', sa.DateTime(timezone=True), nullable=True))
    op.add_column('wearable_connections', sa.Column('scopes', sa.String(length=255), nullable=True))
    op.add_column('wearable_connections', sa.Column('provider_athlete_id', sa.String(length=100), nullable=True))

    # 2. Create oauth_states table
    op.create_table(
        'oauth_states',
        sa.Column('state', sa.String(length=128), primary_key=True),
        sa.Column('athlete_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('athlete_profiles.id', ondelete='CASCADE'), nullable=False),
        sa.Column('provider', sa.String(length=50), nullable=False),
        sa.Column('redirect_url', sa.String(length=500), nullable=True),
        sa.Column('expires_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('used', sa.Boolean(), server_default=sa.text('false'), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index(op.f('ix_oauth_states_athlete_id'), 'oauth_states', ['athlete_id'], unique=False)
    op.create_index(op.f('ix_oauth_states_provider'), 'oauth_states', ['provider'], unique=False)

    # 3. Create wearable_activities table
    op.create_table(
        'wearable_activities',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('athlete_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('athlete_profiles.id', ondelete='CASCADE'), nullable=False),
        sa.Column('provider', sa.String(length=50), nullable=False),
        sa.Column('provider_activity_id', sa.String(length=100), nullable=False),
        sa.Column('activity_name', sa.String(length=255), nullable=False),
        sa.Column('sport_type', sa.String(length=50), nullable=False),
        sa.Column('start_time', sa.DateTime(timezone=True), nullable=False),
        sa.Column('duration_seconds', sa.Integer(), nullable=False),
        sa.Column('distance_meters', sa.Float(), nullable=True),
        sa.Column('elevation_gain_meters', sa.Float(), nullable=True),
        sa.Column('avg_heart_rate', sa.Integer(), nullable=True),
        sa.Column('max_heart_rate', sa.Integer(), nullable=True),
        sa.Column('calories', sa.Float(), nullable=True),
        sa.Column('training_load', sa.Float(), nullable=True),
        sa.Column('data_quality', sa.String(length=30), server_default='valid', nullable=False),
        sa.Column('raw_payload', sa.JSON(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.func.now(), onupdate=sa.func.now(), nullable=False),
        sa.UniqueConstraint('athlete_id', 'provider', 'provider_activity_id', name='uq_athlete_provider_activity'),
    )
    op.create_index(op.f('ix_wearable_activities_athlete_id'), 'wearable_activities', ['athlete_id'], unique=False)
    op.create_index(op.f('ix_wearable_activities_provider'), 'wearable_activities', ['provider'], unique=False)
    op.create_index(op.f('ix_wearable_activities_provider_activity_id'), 'wearable_activities', ['provider_activity_id'], unique=False)
    op.create_index(op.f('ix_wearable_activities_sport_type'), 'wearable_activities', ['sport_type'], unique=False)
    op.create_index(op.f('ix_wearable_activities_start_time'), 'wearable_activities', ['start_time'], unique=False)

    # 4. Create wearable_sync_logs table
    op.create_table(
        'wearable_sync_logs',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('athlete_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('athlete_profiles.id', ondelete='CASCADE'), nullable=False),
        sa.Column('provider', sa.String(length=50), nullable=False),
        sa.Column('sync_type', sa.String(length=30), server_default='manual', nullable=False),
        sa.Column('status', sa.String(length=30), server_default='in_progress', nullable=False),
        sa.Column('records_discovered', sa.Integer(), server_default='0', nullable=False),
        sa.Column('records_inserted', sa.Integer(), server_default='0', nullable=False),
        sa.Column('records_updated', sa.Integer(), server_default='0', nullable=False),
        sa.Column('records_rejected', sa.Integer(), server_default='0', nullable=False),
        sa.Column('error_message', sa.String(length=1000), nullable=True),
        sa.Column('started_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column('completed_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('correlation_id', sa.String(length=64), nullable=False),
    )
    op.create_index(op.f('ix_wearable_sync_logs_athlete_id'), 'wearable_sync_logs', ['athlete_id'], unique=False)
    op.create_index(op.f('ix_wearable_sync_logs_provider'), 'wearable_sync_logs', ['provider'], unique=False)
    op.create_index(op.f('ix_wearable_sync_logs_started_at'), 'wearable_sync_logs', ['started_at'], unique=False)

    # 5. Create analytics_insights table
    op.create_table(
        'analytics_insights',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('athlete_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('athlete_profiles.id', ondelete='CASCADE'), nullable=False),
        sa.Column('category', sa.String(length=50), nullable=False),
        sa.Column('severity', sa.String(length=20), server_default='info', nullable=False),
        sa.Column('title', sa.String(length=200), nullable=False),
        sa.Column('summary', sa.String(length=1000), nullable=False),
        sa.Column('calculation_version', sa.String(length=20), server_default='1.0.0', nullable=False),
        sa.Column('input_window_start', sa.DateTime(timezone=True), nullable=True),
        sa.Column('input_window_end', sa.DateTime(timezone=True), nullable=True),
        sa.Column('provenance_data', sa.JSON(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index(op.f('ix_analytics_insights_athlete_id'), 'analytics_insights', ['athlete_id'], unique=False)
    op.create_index(op.f('ix_analytics_insights_category'), 'analytics_insights', ['category'], unique=False)
    op.create_index(op.f('ix_analytics_insights_created_at'), 'analytics_insights', ['created_at'], unique=False)

    # 6. Create data_quality_rejections table
    op.create_table(
        'data_quality_rejections',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('athlete_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('athlete_profiles.id', ondelete='CASCADE'), nullable=False),
        sa.Column('provider', sa.String(length=50), nullable=False),
        sa.Column('record_type', sa.String(length=50), nullable=False),
        sa.Column('reason', sa.String(length=255), nullable=False),
        sa.Column('raw_payload', sa.JSON(), nullable=True),
        sa.Column('rejected_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index(op.f('ix_data_quality_rejections_athlete_id'), 'data_quality_rejections', ['athlete_id'], unique=False)
    op.create_index(op.f('ix_data_quality_rejections_provider'), 'data_quality_rejections', ['provider'], unique=False)
    op.create_index(op.f('ix_data_quality_rejections_rejected_at'), 'data_quality_rejections', ['rejected_at'], unique=False)


def downgrade() -> None:
    op.drop_table('data_quality_rejections')
    op.drop_table('analytics_insights')
    op.drop_table('wearable_sync_logs')
    op.drop_table('wearable_activities')
    op.drop_table('oauth_states')
    op.drop_column('wearable_connections', 'provider_athlete_id')
    op.drop_column('wearable_connections', 'scopes')
    op.drop_column('wearable_connections', 'token_expires_at')
