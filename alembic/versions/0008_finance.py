"""Create finance tables

Revision ID: 0008
Revises: 0007
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import mysql

revision = '0008'
down_revision = '0007'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        'quotations',
        sa.Column('id', mysql.BIGINT(unsigned=True), primary_key=True, autoincrement=True, nullable=False),
        sa.Column('quotation_ref', sa.String(40), nullable=False),
        sa.Column('carpet_order_id', mysql.BIGINT(unsigned=True), nullable=False),
        sa.Column('revision_no', sa.Integer(), nullable=False),
        sa.Column('currency_code', sa.CHAR(3), nullable=False),
        sa.Column('tax_inclusive', sa.Boolean(), nullable=False),
        sa.Column('subtotal', sa.Numeric(12, 2), nullable=False),
        sa.Column('discount_total', sa.Numeric(12, 2), nullable=False, server_default=sa.text('0')),
        sa.Column('tax_total', sa.Numeric(12, 2), nullable=False, server_default=sa.text('0')),
        sa.Column('total', sa.Numeric(12, 2), nullable=False),
        sa.Column('status', sa.String(20), nullable=False, server_default=sa.text("'DRAFT'")),
        sa.Column('issued_at', mysql.DATETIME(fsp=6), nullable=True),
        sa.Column('expires_at', mysql.DATETIME(fsp=6), nullable=True),
        sa.Column('approved_at', mysql.DATETIME(fsp=6), nullable=True),
        sa.Column('approved_by_customer_at', mysql.DATETIME(fsp=6), nullable=True),
        sa.Column('created_by', mysql.BIGINT(unsigned=True), nullable=False),
        sa.UniqueConstraint('quotation_ref', name='uq_quotations_quotation_ref'),
        sa.UniqueConstraint('carpet_order_id', 'revision_no', name='uq_quotations_carpet_order_id_revision_no'),
        sa.ForeignKeyConstraint(['carpet_order_id'], ["carpet_orders.id"], name='fk_quotations_carpet_order_id'),
        sa.ForeignKeyConstraint(['created_by'], ["users.id"], name='fk_quotations_created_by'),
        sa.CheckConstraint('subtotal >= 0 AND discount_total >= 0 AND discount_total <= subtotal AND tax_total >= 0 AND total >= 0', name='ck_quotations_amounts'),
        sa.CheckConstraint('total = subtotal - discount_total + CASE WHEN tax_inclusive = 1 THEN 0 ELSE tax_total END', name='ck_quotations_total'),
        mysql_engine='InnoDB',
        mysql_charset='utf8mb4',
        mysql_collate='utf8mb4_0900_ai_ci',
    )
    op.create_index('ix_quotations_created_by', 'quotations', ['created_by'])
    op.create_table(
        'quotation_lines',
        sa.Column('id', mysql.BIGINT(unsigned=True), primary_key=True, autoincrement=True, nullable=False),
        sa.Column('quotation_id', mysql.BIGINT(unsigned=True), nullable=False),
        sa.Column('carpet_item_id', mysql.BIGINT(unsigned=True), nullable=True),
        sa.Column('service_id', mysql.BIGINT(unsigned=True), nullable=True),
        sa.Column('description_snapshot', sa.String(255), nullable=False),
        sa.Column('area_sqm_snapshot', sa.Numeric(10, 4), nullable=True),
        sa.Column('rate_per_sqm_snapshot', sa.Numeric(12, 2), nullable=True),
        sa.Column('quantity', sa.Numeric(10, 3), nullable=False),
        sa.Column('unit_code', sa.String(20), nullable=False),
        sa.Column('unit_price', sa.Numeric(12, 2), nullable=False),
        sa.Column('tax_inclusive', sa.Boolean(), nullable=False),
        sa.Column('gross_amount', sa.Numeric(12, 2), nullable=False),
        sa.Column('discount_amount', sa.Numeric(12, 2), nullable=False, server_default=sa.text('0')),
        sa.Column('discount_reason', sa.String(255), nullable=True),
        sa.Column('tax_rate', sa.Numeric(7, 4), nullable=False),
        sa.Column('tax_amount', sa.Numeric(12, 2), nullable=False),
        sa.Column('line_total', sa.Numeric(12, 2), nullable=False),
        sa.ForeignKeyConstraint(['quotation_id'], ["quotations.id"], name='fk_quotation_lines_quotation_id'),
        sa.ForeignKeyConstraint(['carpet_item_id'], ["carpet_items.id"], name='fk_quotation_lines_carpet_item_id'),
        sa.ForeignKeyConstraint(['service_id'], ["services.id"], name='fk_quotation_lines_service_id'),
        sa.CheckConstraint('quantity > 0 AND unit_price >= 0 AND gross_amount >= 0 AND discount_amount >= 0 AND discount_amount <= gross_amount AND tax_rate >= 0 AND tax_amount >= 0', name='ck_quotation_lines_amounts'),
        sa.CheckConstraint('line_total = gross_amount - discount_amount + CASE WHEN tax_inclusive = 1 THEN 0 ELSE tax_amount END', name='ck_quotation_lines_total'),
        mysql_engine='InnoDB',
        mysql_charset='utf8mb4',
        mysql_collate='utf8mb4_0900_ai_ci',
    )
    op.create_index('ix_quotation_lines_quotation_id', 'quotation_lines', ['quotation_id'])
    op.create_index('ix_quotation_lines_carpet_item_id', 'quotation_lines', ['carpet_item_id'])
    op.create_index('ix_quotation_lines_service_id', 'quotation_lines', ['service_id'])
    op.create_table(
        'invoices',
        sa.Column('id', mysql.BIGINT(unsigned=True), primary_key=True, autoincrement=True, nullable=False),
        sa.Column('invoice_ref', sa.String(40), nullable=False),
        sa.Column('customer_id', mysql.BIGINT(unsigned=True), nullable=False),
        sa.Column('currency_code', sa.CHAR(3), nullable=False),
        sa.Column('tax_inclusive', sa.Boolean(), nullable=False),
        sa.Column('subtotal', sa.Numeric(12, 2), nullable=False),
        sa.Column('discount_total', sa.Numeric(12, 2), nullable=False, server_default=sa.text('0')),
        sa.Column('tax_total', sa.Numeric(12, 2), nullable=False, server_default=sa.text('0')),
        sa.Column('total', sa.Numeric(12, 2), nullable=False),
        sa.Column('status', sa.String(20), nullable=False, server_default=sa.text("'DRAFT'")),
        sa.Column('issued_at', mysql.DATETIME(fsp=6), nullable=True),
        sa.Column('due_at', mysql.DATETIME(fsp=6), nullable=True),
        sa.Column('created_by', mysql.BIGINT(unsigned=True), nullable=False),
        sa.Column('version_no', sa.Integer(), nullable=False, server_default=sa.text("1")),
        sa.Column('created_at', mysql.DATETIME(fsp=6), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP(6)")),
        sa.UniqueConstraint('invoice_ref', name='uq_invoices_invoice_ref'),
        sa.ForeignKeyConstraint(['customer_id'], ["customers.id"], name='fk_invoices_customer_id'),
        sa.ForeignKeyConstraint(['created_by'], ["users.id"], name='fk_invoices_created_by'),
        sa.CheckConstraint('subtotal >= 0 AND discount_total >= 0 AND discount_total <= subtotal AND tax_total >= 0 AND total >= 0', name='ck_invoices_amounts'),
        sa.CheckConstraint('total = subtotal - discount_total + CASE WHEN tax_inclusive = 1 THEN 0 ELSE tax_total END', name='ck_invoices_total'),
        sa.CheckConstraint("status IN ('DRAFT','ISSUED')", name='ck_invoices_status'),
        sa.CheckConstraint("(status = 'DRAFT') = (issued_at IS NULL)", name='ck_invoices_issued'),
        mysql_engine='InnoDB',
        mysql_charset='utf8mb4',
        mysql_collate='utf8mb4_0900_ai_ci',
    )
    op.create_index('ix_invoices_customer_id_status', 'invoices', ['customer_id', 'status'])
    op.create_index('ix_invoices_created_by', 'invoices', ['created_by'])
    op.create_table(
        'invoice_sources',
        sa.Column('id', mysql.BIGINT(unsigned=True), primary_key=True, autoincrement=True, nullable=False),
        sa.Column('invoice_id', mysql.BIGINT(unsigned=True), nullable=False),
        sa.Column('carpet_order_id', mysql.BIGINT(unsigned=True), nullable=True),
        sa.Column('service_job_id', mysql.BIGINT(unsigned=True), nullable=True),
        sa.UniqueConstraint('invoice_id', 'carpet_order_id', name='uq_invoice_sources_invoice_id_carpet_order_id'),
        sa.UniqueConstraint('invoice_id', 'service_job_id', name='uq_invoice_sources_invoice_id_service_job_id'),
        sa.ForeignKeyConstraint(['invoice_id'], ["invoices.id"], name='fk_invoice_sources_invoice_id'),
        sa.ForeignKeyConstraint(['carpet_order_id'], ["carpet_orders.id"], name='fk_invoice_sources_carpet_order_id'),
        sa.ForeignKeyConstraint(['service_job_id'], ["service_jobs.id"], name='fk_invoice_sources_service_job_id'),
        sa.CheckConstraint('(carpet_order_id IS NULL) <> (service_job_id IS NULL)', name='ck_invoice_sources_subject'),
        mysql_engine='InnoDB',
        mysql_charset='utf8mb4',
        mysql_collate='utf8mb4_0900_ai_ci',
    )
    op.create_index('ix_invoice_sources_carpet_order_id', 'invoice_sources', ['carpet_order_id'])
    op.create_index('ix_invoice_sources_service_job_id', 'invoice_sources', ['service_job_id'])
    op.create_table(
        'invoice_lines',
        sa.Column('id', mysql.BIGINT(unsigned=True), primary_key=True, autoincrement=True, nullable=False),
        sa.Column('invoice_id', mysql.BIGINT(unsigned=True), nullable=False),
        sa.Column('line_type', sa.String(30), nullable=False),
        sa.Column('service_id', mysql.BIGINT(unsigned=True), nullable=True),
        sa.Column('carpet_item_id', mysql.BIGINT(unsigned=True), nullable=True),
        sa.Column('service_job_line_id', mysql.BIGINT(unsigned=True), nullable=True),
        sa.Column('description_snapshot', sa.String(255), nullable=False),
        sa.Column('quantity', sa.Numeric(10, 3), nullable=False),
        sa.Column('unit_code', sa.String(20), nullable=False),
        sa.Column('unit_price', sa.Numeric(12, 2), nullable=False),
        sa.Column('tax_inclusive', sa.Boolean(), nullable=False),
        sa.Column('gross_amount', sa.Numeric(12, 2), nullable=False),
        sa.Column('discount_amount', sa.Numeric(12, 2), nullable=False, server_default=sa.text('0')),
        sa.Column('discount_reason', sa.String(255), nullable=True),
        sa.Column('tax_rate', sa.Numeric(7, 4), nullable=False),
        sa.Column('tax_amount', sa.Numeric(12, 2), nullable=False),
        sa.Column('line_total', sa.Numeric(12, 2), nullable=False),
        sa.ForeignKeyConstraint(['invoice_id'], ["invoices.id"], name='fk_invoice_lines_invoice_id'),
        sa.ForeignKeyConstraint(['service_id'], ["services.id"], name='fk_invoice_lines_service_id'),
        sa.ForeignKeyConstraint(['carpet_item_id'], ["carpet_items.id"], name='fk_invoice_lines_carpet_item_id'),
        sa.ForeignKeyConstraint(['service_job_line_id'], ["service_job_lines.id"], name='fk_invoice_lines_service_job_line_id'),
        sa.CheckConstraint('quantity > 0 AND unit_price >= 0 AND gross_amount >= 0 AND discount_amount >= 0 AND discount_amount <= gross_amount AND tax_rate >= 0 AND tax_amount >= 0', name='ck_invoice_lines_amounts'),
        sa.CheckConstraint('line_total = gross_amount - discount_amount + CASE WHEN tax_inclusive = 1 THEN 0 ELSE tax_amount END', name='ck_invoice_lines_total'),
        mysql_engine='InnoDB',
        mysql_charset='utf8mb4',
        mysql_collate='utf8mb4_0900_ai_ci',
    )
    op.create_index('ix_invoice_lines_invoice_id', 'invoice_lines', ['invoice_id'])
    op.create_index('ix_invoice_lines_service_id', 'invoice_lines', ['service_id'])
    op.create_index('ix_invoice_lines_carpet_item_id', 'invoice_lines', ['carpet_item_id'])
    op.create_index('ix_invoice_lines_service_job_line_id', 'invoice_lines', ['service_job_line_id'])
    op.create_table(
        'adjustment_notes',
        sa.Column('id', mysql.BIGINT(unsigned=True), primary_key=True, autoincrement=True, nullable=False),
        sa.Column('note_ref', sa.String(40), nullable=False),
        sa.Column('note_type', sa.String(10), nullable=False),
        sa.Column('invoice_id', mysql.BIGINT(unsigned=True), nullable=False),
        sa.Column('reason', sa.String(500), nullable=False),
        sa.Column('total', sa.Numeric(12, 2), nullable=False),
        sa.Column('status', sa.String(20), nullable=False, server_default=sa.text("'DRAFT'")),
        sa.Column('issued_at', mysql.DATETIME(fsp=6), nullable=True),
        sa.Column('created_by', mysql.BIGINT(unsigned=True), nullable=False),
        sa.Column('approved_by', mysql.BIGINT(unsigned=True), nullable=True),
        sa.Column('created_at', mysql.DATETIME(fsp=6), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP(6)")),
        sa.UniqueConstraint('note_ref', name='uq_adjustment_notes_note_ref'),
        sa.ForeignKeyConstraint(['invoice_id'], ["invoices.id"], name='fk_adjustment_notes_invoice_id'),
        sa.ForeignKeyConstraint(['created_by'], ["users.id"], name='fk_adjustment_notes_created_by'),
        sa.ForeignKeyConstraint(['approved_by'], ["users.id"], name='fk_adjustment_notes_approved_by'),
        sa.CheckConstraint("note_type IN ('CREDIT','DEBIT')", name='ck_adjustment_notes_type'),
        sa.CheckConstraint('total > 0', name='ck_adjustment_notes_total'),
        sa.CheckConstraint("status IN ('DRAFT','ISSUED')", name='ck_adjustment_notes_status'),
        sa.CheckConstraint("(status = 'DRAFT') = (issued_at IS NULL)", name='ck_adjustment_notes_issued'),
        mysql_engine='InnoDB',
        mysql_charset='utf8mb4',
        mysql_collate='utf8mb4_0900_ai_ci',
    )
    op.create_index('ix_adjustment_notes_invoice_id', 'adjustment_notes', ['invoice_id'])
    op.create_index('ix_adjustment_notes_created_by', 'adjustment_notes', ['created_by'])
    op.create_index('ix_adjustment_notes_approved_by', 'adjustment_notes', ['approved_by'])
    op.create_table(
        'adjustment_note_lines',
        sa.Column('id', mysql.BIGINT(unsigned=True), primary_key=True, autoincrement=True, nullable=False),
        sa.Column('adjustment_note_id', mysql.BIGINT(unsigned=True), nullable=False),
        sa.Column('invoice_line_id', mysql.BIGINT(unsigned=True), nullable=True),
        sa.Column('description_snapshot', sa.String(255), nullable=False),
        sa.Column('amount', sa.Numeric(12, 2), nullable=False),
        sa.Column('tax_amount', sa.Numeric(12, 2), nullable=False, server_default=sa.text('0')),
        sa.ForeignKeyConstraint(['adjustment_note_id'], ["adjustment_notes.id"], name='fk_adjustment_note_lines_adjustment_note_id'),
        sa.ForeignKeyConstraint(['invoice_line_id'], ["invoice_lines.id"], name='fk_adjustment_note_lines_invoice_line_id'),
        sa.CheckConstraint('amount > 0 AND tax_amount >= 0 AND tax_amount <= amount', name='ck_adjustment_note_lines_amounts'),
        mysql_engine='InnoDB',
        mysql_charset='utf8mb4',
        mysql_collate='utf8mb4_0900_ai_ci',
    )
    op.create_index('ix_adjustment_note_lines_adjustment_note_id', 'adjustment_note_lines', ['adjustment_note_id'])
    op.create_index('ix_adjustment_note_lines_invoice_line_id', 'adjustment_note_lines', ['invoice_line_id'])
    op.create_table(
        'payments',
        sa.Column('id', mysql.BIGINT(unsigned=True), primary_key=True, autoincrement=True, nullable=False),
        sa.Column('payment_ref', sa.String(40), nullable=False),
        sa.Column('customer_id', mysql.BIGINT(unsigned=True), nullable=False),
        sa.Column('payment_method', sa.String(30), nullable=False),
        sa.Column('amount', sa.Numeric(12, 2), nullable=False),
        sa.Column('currency_code', sa.CHAR(3), nullable=False),
        sa.Column('payment_status', sa.String(20), nullable=False, server_default=sa.text("'PENDING'")),
        sa.Column('provider_reference', sa.String(100), nullable=True),
        sa.Column('phone_snapshot', sa.String(20), nullable=True),
        sa.Column('received_at', mysql.DATETIME(fsp=6), nullable=True),
        sa.Column('recorded_by', mysql.BIGINT(unsigned=True), nullable=True),
        sa.Column('idempotency_key', sa.String(100), nullable=True),
        sa.Column('notes', sa.Text(), nullable=True),
        sa.Column('version_no', sa.Integer(), nullable=False, server_default=sa.text("1")),
        sa.Column('created_at', mysql.DATETIME(fsp=6), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP(6)")),
        sa.UniqueConstraint('payment_ref', name='uq_payments_payment_ref'),
        sa.UniqueConstraint('idempotency_key', name='uq_payments_idempotency_key'),
        sa.UniqueConstraint('payment_method', 'provider_reference', name='uq_payments_payment_method_provider_reference'),
        sa.ForeignKeyConstraint(['customer_id'], ["customers.id"], name='fk_payments_customer_id'),
        sa.ForeignKeyConstraint(['recorded_by'], ["users.id"], name='fk_payments_recorded_by'),
        sa.CheckConstraint('amount > 0', name='ck_payments_amount'),
        sa.CheckConstraint("payment_status IN ('PENDING','CONFIRMED','FAILED')", name='ck_payments_status'),
        mysql_engine='InnoDB',
        mysql_charset='utf8mb4',
        mysql_collate='utf8mb4_0900_ai_ci',
    )
    op.create_index('ix_payments_customer_id_received_at', 'payments', ['customer_id', 'received_at'])
    op.create_index('ix_payments_recorded_by', 'payments', ['recorded_by'])
    op.create_table(
        'payment_status_history',
        sa.Column('id', mysql.BIGINT(unsigned=True), primary_key=True, autoincrement=True, nullable=False),
        sa.Column('payment_id', mysql.BIGINT(unsigned=True), nullable=False),
        sa.Column('from_status', sa.String(20), nullable=True),
        sa.Column('to_status', sa.String(20), nullable=False),
        sa.Column('changed_by', mysql.BIGINT(unsigned=True), nullable=True),
        sa.Column('reason', sa.String(500), nullable=True),
        sa.Column('changed_at', mysql.DATETIME(fsp=6), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP(6)")),
        sa.ForeignKeyConstraint(['payment_id'], ["payments.id"], name='fk_payment_status_history_payment_id'),
        sa.ForeignKeyConstraint(['changed_by'], ["users.id"], name='fk_payment_status_history_changed_by'),
        mysql_engine='InnoDB',
        mysql_charset='utf8mb4',
        mysql_collate='utf8mb4_0900_ai_ci',
    )
    op.create_index('ix_payment_status_history_payment_id', 'payment_status_history', ['payment_id'])
    op.create_index('ix_payment_status_history_changed_by', 'payment_status_history', ['changed_by'])
    op.create_table(
        'refunds',
        sa.Column('id', mysql.BIGINT(unsigned=True), primary_key=True, autoincrement=True, nullable=False),
        sa.Column('refund_ref', sa.String(40), nullable=False),
        sa.Column('payment_id', mysql.BIGINT(unsigned=True), nullable=False),
        sa.Column('refund_type', sa.String(30), nullable=False),
        sa.Column('amount', sa.Numeric(12, 2), nullable=False),
        sa.Column('reason', sa.String(500), nullable=False),
        sa.Column('status', sa.String(20), nullable=False, server_default=sa.text("'REQUESTED'")),
        sa.Column('provider_reference', sa.String(100), nullable=True),
        sa.Column('idempotency_key', sa.String(100), nullable=False),
        sa.Column('requested_by', mysql.BIGINT(unsigned=True), nullable=False),
        sa.Column('approved_by', mysql.BIGINT(unsigned=True), nullable=True),
        sa.Column('processed_at', mysql.DATETIME(fsp=6), nullable=True),
        sa.Column('created_at', mysql.DATETIME(fsp=6), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP(6)")),
        sa.UniqueConstraint('refund_ref', name='uq_refunds_refund_ref'),
        sa.UniqueConstraint('provider_reference', name='uq_refunds_provider_reference'),
        sa.UniqueConstraint('idempotency_key', name='uq_refunds_idempotency_key'),
        sa.ForeignKeyConstraint(['payment_id'], ["payments.id"], name='fk_refunds_payment_id'),
        sa.ForeignKeyConstraint(['requested_by'], ["users.id"], name='fk_refunds_requested_by'),
        sa.ForeignKeyConstraint(['approved_by'], ["users.id"], name='fk_refunds_approved_by'),
        sa.CheckConstraint('amount > 0', name='ck_refunds_amount'),
        sa.CheckConstraint("refund_type IN ('REFUND','CHARGEBACK','PROVIDER_REVERSAL')", name='ck_refunds_type'),
        sa.CheckConstraint("status IN ('REQUESTED','APPROVED','COMPLETED','REJECTED','FAILED')", name='ck_refunds_status'),
        mysql_engine='InnoDB',
        mysql_charset='utf8mb4',
        mysql_collate='utf8mb4_0900_ai_ci',
    )
    op.create_index('ix_refunds_payment_id', 'refunds', ['payment_id'])
    op.create_index('ix_refunds_requested_by', 'refunds', ['requested_by'])
    op.create_index('ix_refunds_approved_by', 'refunds', ['approved_by'])
    op.create_table(
        'payment_allocations',
        sa.Column('id', mysql.BIGINT(unsigned=True), primary_key=True, autoincrement=True, nullable=False),
        sa.Column('payment_id', mysql.BIGINT(unsigned=True), nullable=False),
        sa.Column('invoice_id', mysql.BIGINT(unsigned=True), nullable=False),
        sa.Column('entry_type', sa.String(10), nullable=False),
        sa.Column('amount', sa.Numeric(12, 2), nullable=False),
        sa.Column('reverses_allocation_id', mysql.BIGINT(unsigned=True), nullable=True),
        sa.Column('refund_id', mysql.BIGINT(unsigned=True), nullable=True),
        sa.Column('reason', sa.String(500), nullable=True),
        sa.Column('idempotency_key', sa.String(100), nullable=False),
        sa.Column('allocated_by', mysql.BIGINT(unsigned=True), nullable=True),
        sa.Column('allocated_at', mysql.DATETIME(fsp=6), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP(6)")),
        sa.UniqueConstraint('idempotency_key', name='uq_payment_allocations_idempotency_key'),
        sa.ForeignKeyConstraint(['payment_id'], ["payments.id"], name='fk_payment_allocations_payment_id'),
        sa.ForeignKeyConstraint(['invoice_id'], ["invoices.id"], name='fk_payment_allocations_invoice_id'),
        sa.ForeignKeyConstraint(['reverses_allocation_id'], ["payment_allocations.id"], name='fk_payment_allocations_reverses_allocation_id'),
        sa.ForeignKeyConstraint(['refund_id'], ["refunds.id"], name='fk_payment_allocations_refund_id'),
        sa.ForeignKeyConstraint(['allocated_by'], ["users.id"], name='fk_payment_allocations_allocated_by'),
        sa.CheckConstraint("(entry_type = 'ALLOCATE' AND amount > 0 AND reverses_allocation_id IS NULL AND refund_id IS NULL) OR (entry_type = 'REVERSAL' AND amount < 0 AND reverses_allocation_id IS NOT NULL AND reason IS NOT NULL)", name='ck_payment_allocations_entry'),
        mysql_engine='InnoDB',
        mysql_charset='utf8mb4',
        mysql_collate='utf8mb4_0900_ai_ci',
    )
    op.create_index('ix_payment_allocations_invoice_id_payment_id', 'payment_allocations', ['invoice_id', 'payment_id'])
    op.create_index('ix_payment_allocations_payment_id', 'payment_allocations', ['payment_id'])
    op.create_index('ix_payment_allocations_reverses_allocation_id', 'payment_allocations', ['reverses_allocation_id'])
    op.create_index('ix_payment_allocations_refund_id', 'payment_allocations', ['refund_id'])
    op.create_index('ix_payment_allocations_allocated_by', 'payment_allocations', ['allocated_by'])
    op.create_table(
        'mpesa_transactions',
        sa.Column('id', mysql.BIGINT(unsigned=True), primary_key=True, autoincrement=True, nullable=False),
        sa.Column('payment_id', mysql.BIGINT(unsigned=True), nullable=True),
        sa.Column('transaction_type', sa.String(20), nullable=False),
        sa.Column('merchant_request_id', sa.String(100), nullable=True),
        sa.Column('checkout_request_id', sa.String(100), nullable=True),
        sa.Column('mpesa_receipt_no', sa.String(30), nullable=True),
        sa.Column('account_reference', sa.String(100), nullable=True),
        sa.Column('phone_e164', sa.String(64), nullable=False),
        sa.Column('amount', sa.Numeric(12, 2), nullable=False),
        sa.Column('result_code', sa.Integer(), nullable=True),
        sa.Column('result_description', sa.String(500), nullable=True),
        sa.Column('reconciliation_status', sa.String(30), nullable=False, server_default=sa.text("'UNMATCHED'")),
        sa.Column('created_at', mysql.DATETIME(fsp=6), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP(6)")),
        sa.Column('updated_at', mysql.DATETIME(fsp=6), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6)")),
        sa.UniqueConstraint('payment_id', name='uq_mpesa_transactions_payment_id'),
        sa.UniqueConstraint('checkout_request_id', name='uq_mpesa_transactions_checkout_request_id'),
        sa.UniqueConstraint('mpesa_receipt_no', name='uq_mpesa_transactions_mpesa_receipt_no'),
        sa.ForeignKeyConstraint(['payment_id'], ["payments.id"], name='fk_mpesa_transactions_payment_id'),
        sa.CheckConstraint('amount > 0', name='ck_mpesa_transactions_amount'),
        mysql_engine='InnoDB',
        mysql_charset='utf8mb4',
        mysql_collate='utf8mb4_0900_ai_ci',
    )
    op.create_index('ix_mpesa_transactions_reconciliation_status_created_at', 'mpesa_transactions', ['reconciliation_status', 'created_at'])
    op.create_table(
        'mpesa_callbacks',
        sa.Column('id', mysql.BIGINT(unsigned=True), primary_key=True, autoincrement=True, nullable=False),
        sa.Column('callback_type', sa.String(40), nullable=False),
        sa.Column('event_key', sa.CHAR(64), nullable=False),
        sa.Column('payload_sha256', sa.CHAR(64), nullable=False),
        sa.Column('payload_json', sa.JSON(), nullable=False),
        sa.Column('source_ip', sa.String(45), nullable=True),
        sa.Column('received_at', mysql.DATETIME(fsp=6), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP(6)")),
        sa.UniqueConstraint('event_key', name='uq_mpesa_callbacks_event_key'),
        mysql_engine='InnoDB',
        mysql_charset='utf8mb4',
        mysql_collate='utf8mb4_0900_ai_ci',
    )
    op.create_index('ix_mpesa_callbacks_received_at', 'mpesa_callbacks', ['received_at'])
    op.create_table(
        'mpesa_callback_processing',
        sa.Column('id', mysql.BIGINT(unsigned=True), primary_key=True, autoincrement=True, nullable=False),
        sa.Column('callback_id', mysql.BIGINT(unsigned=True), nullable=False),
        sa.Column('attempt_no', sa.Integer(), nullable=False),
        sa.Column('mpesa_transaction_id', mysql.BIGINT(unsigned=True), nullable=True),
        sa.Column('outcome', sa.String(30), nullable=False),
        sa.Column('error_message', sa.String(500), nullable=True),
        sa.Column('processed_at', mysql.DATETIME(fsp=6), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP(6)")),
        sa.UniqueConstraint('callback_id', 'attempt_no', name='uq_mpesa_callback_processing_callback_id_attempt_no'),
        sa.ForeignKeyConstraint(['callback_id'], ["mpesa_callbacks.id"], name='fk_mpesa_callback_processing_callback_id'),
        sa.ForeignKeyConstraint(['mpesa_transaction_id'], ["mpesa_transactions.id"], name='fk_mpesa_callback_processing_mpesa_transaction_id'),
        mysql_engine='InnoDB',
        mysql_charset='utf8mb4',
        mysql_collate='utf8mb4_0900_ai_ci',
    )
    op.create_index('ix_mpesa_callback_processing_mpesa_transaction_id', 'mpesa_callback_processing', ['mpesa_transaction_id'])


def downgrade() -> None:
    op.drop_table('mpesa_callback_processing')
    op.drop_table('mpesa_callbacks')
    op.drop_table('mpesa_transactions')
    op.drop_table('payment_allocations')
    op.drop_table('refunds')
    op.drop_table('payment_status_history')
    op.drop_table('payments')
    op.drop_table('adjustment_note_lines')
    op.drop_table('adjustment_notes')
    op.drop_table('invoice_lines')
    op.drop_table('invoice_sources')
    op.drop_table('invoices')
    op.drop_table('quotation_lines')
    op.drop_table('quotations')
