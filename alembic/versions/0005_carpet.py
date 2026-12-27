"""Create carpet tables

Revision ID: 0005
Revises: 0004
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import mysql

revision = '0005'
down_revision = '0004'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        'carpet_orders',
        sa.Column('id', mysql.BIGINT(unsigned=True), primary_key=True, autoincrement=True, nullable=False),
        sa.Column('order_ref', sa.String(40), nullable=False),
        sa.Column('customer_id', mysql.BIGINT(unsigned=True), nullable=False),
        sa.Column('source_code', sa.String(30), nullable=False),
        sa.Column('pickup_request_id', mysql.BIGINT(unsigned=True), nullable=True),
        sa.Column('fulfillment_method', sa.String(30), nullable=False),
        sa.Column('order_status', sa.String(30), nullable=False),
        sa.Column('received_at', mysql.DATETIME(fsp=6), nullable=True),
        sa.Column('notes', sa.Text(), nullable=True),
        sa.Column('created_by', mysql.BIGINT(unsigned=True), nullable=False),
        sa.Column('version_no', sa.Integer(), nullable=False, server_default=sa.text("1")),
        sa.Column('created_at', mysql.DATETIME(fsp=6), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP(6)")),
        sa.Column('updated_at', mysql.DATETIME(fsp=6), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6)")),
        sa.UniqueConstraint('order_ref', name='uq_carpet_orders_order_ref'),
        sa.ForeignKeyConstraint(['customer_id'], ["customers.id"], name='fk_carpet_orders_customer_id'),
        sa.ForeignKeyConstraint(['pickup_request_id'], ["pickup_requests.id"], name='fk_carpet_orders_pickup_request_id'),
        sa.ForeignKeyConstraint(['created_by'], ["users.id"], name='fk_carpet_orders_created_by'),
        mysql_engine='InnoDB',
        mysql_charset='utf8mb4',
        mysql_collate='utf8mb4_0900_ai_ci',
    )
    op.create_index('ix_carpet_orders_customer_id_created_at', 'carpet_orders', ['customer_id', 'created_at'])
    op.create_index('ix_carpet_orders_pickup_request_id', 'carpet_orders', ['pickup_request_id'])
    op.create_index('ix_carpet_orders_created_by', 'carpet_orders', ['created_by'])
    op.create_table(
        'carpet_items',
        sa.Column('id', mysql.BIGINT(unsigned=True), primary_key=True, autoincrement=True, nullable=False),
        sa.Column('item_ref', sa.String(40), nullable=False),
        sa.Column('carpet_order_id', mysql.BIGINT(unsigned=True), nullable=False),
        sa.Column('description', sa.String(500), nullable=True),
        sa.Column('item_status', sa.String(30), nullable=False),
        sa.Column('measured_at', mysql.DATETIME(fsp=6), nullable=True),
        sa.Column('ready_at', mysql.DATETIME(fsp=6), nullable=True),
        sa.Column('ready_notified_at', mysql.DATETIME(fsp=6), nullable=True),
        sa.Column('released_at', mysql.DATETIME(fsp=6), nullable=True),
        sa.Column('assigned_user_id', mysql.BIGINT(unsigned=True), nullable=True),
        sa.Column('version_no', sa.Integer(), nullable=False, server_default=sa.text("1")),
        sa.Column('created_at', mysql.DATETIME(fsp=6), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP(6)")),
        sa.Column('updated_at', mysql.DATETIME(fsp=6), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6)")),
        sa.UniqueConstraint('item_ref', name='uq_carpet_items_item_ref'),
        sa.UniqueConstraint('id', 'carpet_order_id', name='uq_carpet_items_id_carpet_order_id'),
        sa.ForeignKeyConstraint(['carpet_order_id'], ["carpet_orders.id"], name='fk_carpet_items_carpet_order_id'),
        sa.ForeignKeyConstraint(['assigned_user_id'], ["users.id"], name='fk_carpet_items_assigned_user_id'),
        mysql_engine='InnoDB',
        mysql_charset='utf8mb4',
        mysql_collate='utf8mb4_0900_ai_ci',
    )
    op.create_index('ix_carpet_items_carpet_order_id_item_status', 'carpet_items', ['carpet_order_id', 'item_status'])
    op.create_index('ix_carpet_items_item_status_ready_notified_at', 'carpet_items', ['item_status', 'ready_notified_at'])
    op.create_index('ix_carpet_items_assigned_user_id', 'carpet_items', ['assigned_user_id'])
    op.create_table(
        'carpet_item_services',
        sa.Column('id', mysql.BIGINT(unsigned=True), primary_key=True, autoincrement=True, nullable=False),
        sa.Column('carpet_item_id', mysql.BIGINT(unsigned=True), nullable=False),
        sa.Column('service_id', mysql.BIGINT(unsigned=True), nullable=False),
        sa.Column('service_name_snapshot', sa.String(150), nullable=False),
        sa.Column('status', sa.String(20), nullable=False, server_default=sa.text("'ACTIVE'")),
        sa.Column('added_by', mysql.BIGINT(unsigned=True), nullable=False),
        sa.Column('added_at', mysql.DATETIME(fsp=6), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP(6)")),
        sa.UniqueConstraint('carpet_item_id', 'service_id', name='uq_carpet_item_services_carpet_item_id_service_id'),
        sa.ForeignKeyConstraint(['carpet_item_id'], ["carpet_items.id"], name='fk_carpet_item_services_carpet_item_id'),
        sa.ForeignKeyConstraint(['service_id'], ["services.id"], name='fk_carpet_item_services_service_id'),
        sa.ForeignKeyConstraint(['added_by'], ["users.id"], name='fk_carpet_item_services_added_by'),
        sa.CheckConstraint("status IN ('ACTIVE','CANCELLED')", name='ck_carpet_item_services_status'),
        mysql_engine='InnoDB',
        mysql_charset='utf8mb4',
        mysql_collate='utf8mb4_0900_ai_ci',
    )
    op.create_index('ix_carpet_item_services_service_id', 'carpet_item_services', ['service_id'])
    op.create_index('ix_carpet_item_services_added_by', 'carpet_item_services', ['added_by'])
    op.create_table(
        'carpet_measurements',
        sa.Column('id', mysql.BIGINT(unsigned=True), primary_key=True, autoincrement=True, nullable=False),
        sa.Column('carpet_item_id', mysql.BIGINT(unsigned=True), nullable=False),
        sa.Column('revision_no', sa.Integer(), nullable=False),
        sa.Column('length_m', sa.Numeric(9, 3), nullable=False),
        sa.Column('width_m', sa.Numeric(9, 3), nullable=False),
        sa.Column('area_sqm', sa.Numeric(10, 4), nullable=False),
        sa.Column('rounding_rule_code', sa.String(40), nullable=False),
        sa.Column('measured_by', mysql.BIGINT(unsigned=True), nullable=False),
        sa.Column('measured_at', mysql.DATETIME(fsp=6), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP(6)")),
        sa.Column('correction_reason', sa.String(500), nullable=True),
        sa.UniqueConstraint('carpet_item_id', 'revision_no', name='uq_carpet_measurements_carpet_item_id_revision_no'),
        sa.ForeignKeyConstraint(['carpet_item_id'], ["carpet_items.id"], name='fk_carpet_measurements_carpet_item_id'),
        sa.ForeignKeyConstraint(['measured_by'], ["users.id"], name='fk_carpet_measurements_measured_by'),
        sa.CheckConstraint('length_m > 0 AND width_m > 0 AND area_sqm > 0', name='ck_carpet_measurements_positive'),
        sa.CheckConstraint('revision_no = 1 OR correction_reason IS NOT NULL', name='ck_carpet_measurements_revision'),
        mysql_engine='InnoDB',
        mysql_charset='utf8mb4',
        mysql_collate='utf8mb4_0900_ai_ci',
    )
    op.create_index('ix_carpet_measurements_measured_by', 'carpet_measurements', ['measured_by'])
    op.create_table(
        'condition_records',
        sa.Column('id', mysql.BIGINT(unsigned=True), primary_key=True, autoincrement=True, nullable=False),
        sa.Column('carpet_item_id', mysql.BIGINT(unsigned=True), nullable=False),
        sa.Column('record_type', sa.String(30), nullable=False),
        sa.Column('notes', sa.Text(), nullable=True),
        sa.Column('recorded_by', mysql.BIGINT(unsigned=True), nullable=False),
        sa.Column('recorded_at', mysql.DATETIME(fsp=6), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP(6)")),
        sa.Column('is_required_for_cleaning', sa.Boolean(), nullable=False, server_default=sa.text('0')),
        sa.ForeignKeyConstraint(['carpet_item_id'], ["carpet_items.id"], name='fk_condition_records_carpet_item_id'),
        sa.ForeignKeyConstraint(['recorded_by'], ["users.id"], name='fk_condition_records_recorded_by'),
        mysql_engine='InnoDB',
        mysql_charset='utf8mb4',
        mysql_collate='utf8mb4_0900_ai_ci',
    )
    op.create_index('ix_condition_records_carpet_item_id', 'condition_records', ['carpet_item_id'])
    op.create_index('ix_condition_records_recorded_by', 'condition_records', ['recorded_by'])
    op.create_table(
        'condition_record_files',
        sa.Column('condition_record_id', mysql.BIGINT(unsigned=True), primary_key=True, autoincrement=False, nullable=False),
        sa.Column('file_asset_id', mysql.BIGINT(unsigned=True), primary_key=True, autoincrement=False, nullable=False),
        sa.Column('sort_order', sa.Integer(), nullable=False, server_default=sa.text('0')),
        sa.ForeignKeyConstraint(['condition_record_id'], ["condition_records.id"], name='fk_condition_record_files_condition_record_id'),
        sa.ForeignKeyConstraint(['file_asset_id'], ["file_assets.id"], name='fk_condition_record_files_file_asset_id'),
        mysql_engine='InnoDB',
        mysql_charset='utf8mb4',
        mysql_collate='utf8mb4_0900_ai_ci',
    )
    op.create_index('ix_condition_record_files_file_asset_id', 'condition_record_files', ['file_asset_id'])
    op.create_table(
        'carpet_status_history',
        sa.Column('id', mysql.BIGINT(unsigned=True), primary_key=True, autoincrement=True, nullable=False),
        sa.Column('carpet_item_id', mysql.BIGINT(unsigned=True), nullable=False),
        sa.Column('from_status', sa.String(30), nullable=True),
        sa.Column('to_status', sa.String(30), nullable=False),
        sa.Column('changed_by', mysql.BIGINT(unsigned=True), nullable=False),
        sa.Column('reason', sa.String(500), nullable=True),
        sa.Column('changed_at', mysql.DATETIME(fsp=6), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP(6)")),
        sa.ForeignKeyConstraint(['carpet_item_id'], ["carpet_items.id"], name='fk_carpet_status_history_carpet_item_id'),
        sa.ForeignKeyConstraint(['changed_by'], ["users.id"], name='fk_carpet_status_history_changed_by'),
        mysql_engine='InnoDB',
        mysql_charset='utf8mb4',
        mysql_collate='utf8mb4_0900_ai_ci',
    )
    op.create_index('ix_carpet_status_history_carpet_item_id', 'carpet_status_history', ['carpet_item_id'])
    op.create_index('ix_carpet_status_history_changed_by', 'carpet_status_history', ['changed_by'])


def downgrade() -> None:
    op.drop_table('carpet_status_history')
    op.drop_table('condition_record_files')
    op.drop_table('condition_records')
    op.drop_table('carpet_measurements')
    op.drop_table('carpet_item_services')
    op.drop_table('carpet_items')
    op.drop_table('carpet_orders')
