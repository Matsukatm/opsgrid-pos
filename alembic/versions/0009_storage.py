"""Create storage tables

Revision ID: 0009
Revises: 0008
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import mysql

revision = '0009'
down_revision = '0008'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        'storage_policies',
        sa.Column('id', mysql.BIGINT(unsigned=True), primary_key=True, autoincrement=True, nullable=False),
        sa.Column('policy_name', sa.String(100), nullable=False),
        sa.Column('grace_calendar_days', sa.Integer(), nullable=False),
        sa.Column('daily_fee', sa.Numeric(12, 2), nullable=False),
        sa.Column('charge_scope', sa.String(10), nullable=False),
        sa.Column('timezone_name', sa.String(64), nullable=False),
        sa.Column('effective_from', sa.Date(), nullable=False),
        sa.Column('effective_to', sa.Date(), nullable=True),
        sa.Column('is_active', sa.Boolean(), nullable=False, server_default=sa.text('0')),
        sa.CheckConstraint('grace_calendar_days >= 0 AND daily_fee >= 0', name='ck_storage_policies_values'),
        sa.CheckConstraint("charge_scope IN ('ITEM','ORDER')", name='ck_storage_policies_scope'),
        mysql_engine='InnoDB',
        mysql_charset='utf8mb4',
        mysql_collate='utf8mb4_0900_ai_ci',
    )
    op.create_table(
        'storage_policy_snapshots',
        sa.Column('id', mysql.BIGINT(unsigned=True), primary_key=True, autoincrement=True, nullable=False),
        sa.Column('storage_policy_id', mysql.BIGINT(unsigned=True), nullable=False),
        sa.Column('carpet_order_id', mysql.BIGINT(unsigned=True), nullable=False),
        sa.Column('carpet_item_id', mysql.BIGINT(unsigned=True), nullable=True),
        sa.Column('grace_days_snapshot', sa.Integer(), nullable=False),
        sa.Column('daily_fee_snapshot', sa.Numeric(12, 2), nullable=False),
        sa.Column('charge_scope_snapshot', sa.String(10), nullable=False),
        sa.Column('timezone_snapshot', sa.String(64), nullable=False),
        sa.Column('clock_started_at', mysql.DATETIME(fsp=6), nullable=False),
        sa.Column('grace_end_local_date', sa.Date(), nullable=False),
        sa.Column('accrual_start_local_date', sa.Date(), nullable=False),
        sa.Column('created_at', mysql.DATETIME(fsp=6), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP(6)")),
        sa.Column('scope_key', sa.String(40), sa.Computed("CASE WHEN charge_scope_snapshot = 'ITEM' THEN CONCAT('ITEM-', carpet_item_id) ELSE CONCAT('ORDER-', carpet_order_id) END", persisted=True), nullable=False),
        sa.UniqueConstraint('scope_key', name='uq_storage_policy_snapshots_scope_key'),
        sa.ForeignKeyConstraint(['storage_policy_id'], ["storage_policies.id"], name='fk_storage_policy_snapshots_storage_policy_id'),
        sa.ForeignKeyConstraint(['carpet_order_id'], ["carpet_orders.id"], name='fk_storage_policy_snapshots_carpet_order_id'),
        sa.ForeignKeyConstraint(['carpet_item_id', 'carpet_order_id'], ['carpet_items.id', 'carpet_items.carpet_order_id'], name='fk_storage_policy_snapshots_carpet_item_id_carpet_order_id'),
        sa.CheckConstraint("(charge_scope_snapshot = 'ITEM' AND carpet_item_id IS NOT NULL) OR (charge_scope_snapshot = 'ORDER' AND carpet_item_id IS NULL)", name='ck_storage_policy_snapshots_scope'),
        sa.CheckConstraint('accrual_start_local_date > grace_end_local_date', name='ck_storage_policy_snapshots_dates'),
        mysql_engine='InnoDB',
        mysql_charset='utf8mb4',
        mysql_collate='utf8mb4_0900_ai_ci',
    )
    op.create_index('ix_storage_policy_snapshots_storage_policy_id', 'storage_policy_snapshots', ['storage_policy_id'])
    op.create_index('ix_storage_policy_snapshots_carpet_order_id', 'storage_policy_snapshots', ['carpet_order_id'])
    op.create_index('ix_storage_policy_snapshots_carpet_item_id_carpet_order_id', 'storage_policy_snapshots', ['carpet_item_id', 'carpet_order_id'])
    op.create_table(
        'storage_accruals',
        sa.Column('id', mysql.BIGINT(unsigned=True), primary_key=True, autoincrement=True, nullable=False),
        sa.Column('policy_snapshot_id', mysql.BIGINT(unsigned=True), nullable=False),
        sa.Column('billing_date', sa.Date(), nullable=False),
        sa.Column('amount', sa.Numeric(12, 2), nullable=False),
        sa.Column('created_at', mysql.DATETIME(fsp=6), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP(6)")),
        sa.UniqueConstraint('policy_snapshot_id', 'billing_date', name='uq_storage_accruals_policy_snapshot_id_billing_date'),
        sa.ForeignKeyConstraint(['policy_snapshot_id'], ["storage_policy_snapshots.id"], name='fk_storage_accruals_policy_snapshot_id'),
        sa.CheckConstraint('amount >= 0', name='ck_storage_accruals_amount'),
        mysql_engine='InnoDB',
        mysql_charset='utf8mb4',
        mysql_collate='utf8mb4_0900_ai_ci',
    )
    op.create_index('ix_storage_accruals_billing_date', 'storage_accruals', ['billing_date'])
    op.create_table(
        'storage_accrual_invoicings',
        sa.Column('accrual_id', mysql.BIGINT(unsigned=True), primary_key=True, autoincrement=False, nullable=False),
        sa.Column('invoice_line_id', mysql.BIGINT(unsigned=True), nullable=False),
        sa.Column('created_at', mysql.DATETIME(fsp=6), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP(6)")),
        sa.ForeignKeyConstraint(['accrual_id'], ["storage_accruals.id"], name='fk_storage_accrual_invoicings_accrual_id'),
        sa.ForeignKeyConstraint(['invoice_line_id'], ["invoice_lines.id"], name='fk_storage_accrual_invoicings_invoice_line_id'),
        mysql_engine='InnoDB',
        mysql_charset='utf8mb4',
        mysql_collate='utf8mb4_0900_ai_ci',
    )
    op.create_index('ix_storage_accrual_invoicings_invoice_line_id', 'storage_accrual_invoicings', ['invoice_line_id'])


def downgrade() -> None:
    op.drop_table('storage_accrual_invoicings')
    op.drop_table('storage_accruals')
    op.drop_table('storage_policy_snapshots')
    op.drop_table('storage_policies')
