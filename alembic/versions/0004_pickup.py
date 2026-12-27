"""Create pickup tables

Revision ID: 0004
Revises: 0003
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import mysql

revision = '0004'
down_revision = '0003'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        'pickup_requests',
        sa.Column('id', mysql.BIGINT(unsigned=True), primary_key=True, autoincrement=True, nullable=False),
        sa.Column('request_ref', sa.String(40), nullable=False),
        sa.Column('customer_id', mysql.BIGINT(unsigned=True), nullable=True),
        sa.Column('customer_name_snapshot', sa.String(150), nullable=False),
        sa.Column('phone_snapshot', sa.String(20), nullable=False),
        sa.Column('pickup_address_text', sa.Text(), nullable=False),
        sa.Column('preferred_date', sa.Date(), nullable=False),
        sa.Column('estimated_item_count', sa.Integer(), nullable=True),
        sa.Column('instructions', sa.Text(), nullable=True),
        sa.Column('status', sa.String(30), nullable=False),
        sa.Column('availability_confirmed_at', mysql.DATETIME(fsp=6), nullable=True),
        sa.Column('confirmed_by', mysql.BIGINT(unsigned=True), nullable=True),
        sa.Column('confirmation_channel', sa.String(20), nullable=True),
        sa.Column('created_at', mysql.DATETIME(fsp=6), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP(6)")),
        sa.UniqueConstraint('request_ref', name='uq_pickup_requests_request_ref'),
        sa.ForeignKeyConstraint(['customer_id'], ["customers.id"], name='fk_pickup_requests_customer_id'),
        sa.ForeignKeyConstraint(['confirmed_by'], ["users.id"], name='fk_pickup_requests_confirmed_by'),
        mysql_engine='InnoDB',
        mysql_charset='utf8mb4',
        mysql_collate='utf8mb4_0900_ai_ci',
    )
    op.create_index('ix_pickup_requests_status_preferred_date', 'pickup_requests', ['status', 'preferred_date'])
    op.create_index('ix_pickup_requests_customer_id', 'pickup_requests', ['customer_id'])
    op.create_index('ix_pickup_requests_confirmed_by', 'pickup_requests', ['confirmed_by'])
    op.create_table(
        'pickup_request_events',
        sa.Column('id', mysql.BIGINT(unsigned=True), primary_key=True, autoincrement=True, nullable=False),
        sa.Column('pickup_request_id', mysql.BIGINT(unsigned=True), nullable=False),
        sa.Column('event_type', sa.String(40), nullable=False),
        sa.Column('event_at', mysql.DATETIME(fsp=6), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP(6)")),
        sa.Column('actor_user_id', mysql.BIGINT(unsigned=True), nullable=True),
        sa.Column('customer_confirmation_ref', sa.String(100), nullable=True),
        sa.Column('notes', sa.Text(), nullable=True),
        sa.ForeignKeyConstraint(['pickup_request_id'], ["pickup_requests.id"], name='fk_pickup_request_events_pickup_request_id'),
        sa.ForeignKeyConstraint(['actor_user_id'], ["users.id"], name='fk_pickup_request_events_actor_user_id'),
        mysql_engine='InnoDB',
        mysql_charset='utf8mb4',
        mysql_collate='utf8mb4_0900_ai_ci',
    )
    op.create_index('ix_pickup_request_events_pickup_request_id', 'pickup_request_events', ['pickup_request_id'])
    op.create_index('ix_pickup_request_events_actor_user_id', 'pickup_request_events', ['actor_user_id'])
    op.create_table(
        'pickup_dispatches',
        sa.Column('id', mysql.BIGINT(unsigned=True), primary_key=True, autoincrement=True, nullable=False),
        sa.Column('dispatch_ref', sa.String(40), nullable=False),
        sa.Column('pickup_request_id', mysql.BIGINT(unsigned=True), nullable=False),
        sa.Column('assigned_user_id', mysql.BIGINT(unsigned=True), nullable=True),
        sa.Column('scheduled_start', mysql.DATETIME(fsp=6), nullable=True),
        sa.Column('scheduled_end', mysql.DATETIME(fsp=6), nullable=True),
        sa.Column('dispatch_status', sa.String(30), nullable=False),
        sa.Column('dispatched_at', mysql.DATETIME(fsp=6), nullable=True),
        sa.Column('completed_at', mysql.DATETIME(fsp=6), nullable=True),
        sa.Column('failure_reason', sa.String(500), nullable=True),
        sa.Column('created_by', mysql.BIGINT(unsigned=True), nullable=False),
        sa.UniqueConstraint('dispatch_ref', name='uq_pickup_dispatches_dispatch_ref'),
        sa.ForeignKeyConstraint(['pickup_request_id'], ["pickup_requests.id"], name='fk_pickup_dispatches_pickup_request_id'),
        sa.ForeignKeyConstraint(['assigned_user_id'], ["users.id"], name='fk_pickup_dispatches_assigned_user_id'),
        sa.ForeignKeyConstraint(['created_by'], ["users.id"], name='fk_pickup_dispatches_created_by'),
        mysql_engine='InnoDB',
        mysql_charset='utf8mb4',
        mysql_collate='utf8mb4_0900_ai_ci',
    )
    op.create_index('ix_pickup_dispatches_assigned_user_id_scheduled_start', 'pickup_dispatches', ['assigned_user_id', 'scheduled_start'])
    op.create_index('ix_pickup_dispatches_pickup_request_id', 'pickup_dispatches', ['pickup_request_id'])
    op.create_index('ix_pickup_dispatches_created_by', 'pickup_dispatches', ['created_by'])


def downgrade() -> None:
    op.drop_table('pickup_dispatches')
    op.drop_table('pickup_request_events')
    op.drop_table('pickup_requests')
