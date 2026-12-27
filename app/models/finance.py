"""ORM models: finance domain."""
from __future__ import annotations

from datetime import date, datetime, time
from decimal import Decimal
from typing import Any

import sqlalchemy as sa
from sqlalchemy.dialects import mysql
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.schema import FetchedValue

from app.db.base import Base


class Quotation(Base):
    """Quotation header."""

    __tablename__ = "quotations"
    __table_args__ = (
        sa.UniqueConstraint('quotation_ref', name='uq_quotations_quotation_ref'),
        sa.UniqueConstraint('carpet_order_id', 'revision_no', name='uq_quotations_carpet_order_id_revision_no'),
        sa.ForeignKeyConstraint(['carpet_order_id'], ["carpet_orders.id"], name='fk_quotations_carpet_order_id'),
        sa.ForeignKeyConstraint(['created_by'], ["users.id"], name='fk_quotations_created_by'),
        sa.CheckConstraint('subtotal >= 0 AND discount_total >= 0 AND discount_total <= subtotal AND tax_total >= 0 AND total >= 0', name='ck_quotations_amounts'),
        sa.CheckConstraint('total = subtotal - discount_total + CASE WHEN tax_inclusive = 1 THEN 0 ELSE tax_total END', name='ck_quotations_total'),
        sa.Index('ix_quotations_created_by', 'created_by'),
        {'mysql_engine': 'InnoDB', 'mysql_charset': 'utf8mb4', 'mysql_collate': 'utf8mb4_0900_ai_ci'},
    )

    id: Mapped[int] = mapped_column(mysql.BIGINT(unsigned=True), primary_key=True, autoincrement=True, nullable=False)
    quotation_ref: Mapped[str] = mapped_column(sa.String(40), nullable=False)
    carpet_order_id: Mapped[int] = mapped_column(mysql.BIGINT(unsigned=True), nullable=False)
    revision_no: Mapped[int] = mapped_column(sa.Integer(), nullable=False)
    currency_code: Mapped[str] = mapped_column(sa.CHAR(3), nullable=False)
    tax_inclusive: Mapped[bool] = mapped_column(sa.Boolean(), nullable=False)
    subtotal: Mapped[Decimal] = mapped_column(sa.Numeric(12, 2), nullable=False)
    discount_total: Mapped[Decimal] = mapped_column(sa.Numeric(12, 2), nullable=False, server_default=sa.text('0'))
    tax_total: Mapped[Decimal] = mapped_column(sa.Numeric(12, 2), nullable=False, server_default=sa.text('0'))
    total: Mapped[Decimal] = mapped_column(sa.Numeric(12, 2), nullable=False)
    status: Mapped[str] = mapped_column(sa.String(20), nullable=False, server_default=sa.text("'DRAFT'"))
    issued_at: Mapped[datetime | None] = mapped_column(mysql.DATETIME(fsp=6), nullable=True)
    expires_at: Mapped[datetime | None] = mapped_column(mysql.DATETIME(fsp=6), nullable=True)
    approved_at: Mapped[datetime | None] = mapped_column(mysql.DATETIME(fsp=6), nullable=True)
    approved_by_customer_at: Mapped[datetime | None] = mapped_column(mysql.DATETIME(fsp=6), nullable=True)
    created_by: Mapped[int] = mapped_column(mysql.BIGINT(unsigned=True), nullable=False)
    lines: Mapped[list["QuotationLine"]] = relationship(back_populates="quotation", foreign_keys="QuotationLine.quotation_id", lazy="raise")


class QuotationLine(Base):
    """Quoted lines."""

    __tablename__ = "quotation_lines"
    __table_args__ = (
        sa.ForeignKeyConstraint(['quotation_id'], ["quotations.id"], name='fk_quotation_lines_quotation_id'),
        sa.ForeignKeyConstraint(['carpet_item_id'], ["carpet_items.id"], name='fk_quotation_lines_carpet_item_id'),
        sa.ForeignKeyConstraint(['service_id'], ["services.id"], name='fk_quotation_lines_service_id'),
        sa.CheckConstraint('quantity > 0 AND unit_price >= 0 AND gross_amount >= 0 AND discount_amount >= 0 AND discount_amount <= gross_amount AND tax_rate >= 0 AND tax_amount >= 0', name='ck_quotation_lines_amounts'),
        sa.CheckConstraint('line_total = gross_amount - discount_amount + CASE WHEN tax_inclusive = 1 THEN 0 ELSE tax_amount END', name='ck_quotation_lines_total'),
        sa.Index('ix_quotation_lines_quotation_id', 'quotation_id'),
        sa.Index('ix_quotation_lines_carpet_item_id', 'carpet_item_id'),
        sa.Index('ix_quotation_lines_service_id', 'service_id'),
        {'mysql_engine': 'InnoDB', 'mysql_charset': 'utf8mb4', 'mysql_collate': 'utf8mb4_0900_ai_ci'},
    )

    id: Mapped[int] = mapped_column(mysql.BIGINT(unsigned=True), primary_key=True, autoincrement=True, nullable=False)
    quotation_id: Mapped[int] = mapped_column(mysql.BIGINT(unsigned=True), nullable=False)
    carpet_item_id: Mapped[int | None] = mapped_column(mysql.BIGINT(unsigned=True), nullable=True)
    service_id: Mapped[int | None] = mapped_column(mysql.BIGINT(unsigned=True), nullable=True)
    description_snapshot: Mapped[str] = mapped_column(sa.String(255), nullable=False)
    area_sqm_snapshot: Mapped[Decimal | None] = mapped_column(sa.Numeric(10, 4), nullable=True)
    rate_per_sqm_snapshot: Mapped[Decimal | None] = mapped_column(sa.Numeric(12, 2), nullable=True)
    quantity: Mapped[Decimal] = mapped_column(sa.Numeric(10, 3), nullable=False)
    unit_code: Mapped[str] = mapped_column(sa.String(20), nullable=False)
    unit_price: Mapped[Decimal] = mapped_column(sa.Numeric(12, 2), nullable=False)
    tax_inclusive: Mapped[bool] = mapped_column(sa.Boolean(), nullable=False)
    gross_amount: Mapped[Decimal] = mapped_column(sa.Numeric(12, 2), nullable=False)
    discount_amount: Mapped[Decimal] = mapped_column(sa.Numeric(12, 2), nullable=False, server_default=sa.text('0'))
    discount_reason: Mapped[str | None] = mapped_column(sa.String(255), nullable=True)
    tax_rate: Mapped[Decimal] = mapped_column(sa.Numeric(7, 4), nullable=False)
    tax_amount: Mapped[Decimal] = mapped_column(sa.Numeric(12, 2), nullable=False)
    line_total: Mapped[Decimal] = mapped_column(sa.Numeric(12, 2), nullable=False)
    quotation: Mapped["Quotation"] = relationship(back_populates="lines", foreign_keys=[quotation_id], lazy="raise")


class Invoice(Base):
    """Invoice header; frozen once issued."""

    __tablename__ = "invoices"
    __table_args__ = (
        sa.UniqueConstraint('invoice_ref', name='uq_invoices_invoice_ref'),
        sa.ForeignKeyConstraint(['customer_id'], ["customers.id"], name='fk_invoices_customer_id'),
        sa.ForeignKeyConstraint(['created_by'], ["users.id"], name='fk_invoices_created_by'),
        sa.CheckConstraint('subtotal >= 0 AND discount_total >= 0 AND discount_total <= subtotal AND tax_total >= 0 AND total >= 0', name='ck_invoices_amounts'),
        sa.CheckConstraint('total = subtotal - discount_total + CASE WHEN tax_inclusive = 1 THEN 0 ELSE tax_total END', name='ck_invoices_total'),
        sa.CheckConstraint("status IN ('DRAFT','ISSUED')", name='ck_invoices_status'),
        sa.CheckConstraint("(status = 'DRAFT') = (issued_at IS NULL)", name='ck_invoices_issued'),
        sa.Index('ix_invoices_customer_id_status', 'customer_id', 'status'),
        sa.Index('ix_invoices_created_by', 'created_by'),
        {'mysql_engine': 'InnoDB', 'mysql_charset': 'utf8mb4', 'mysql_collate': 'utf8mb4_0900_ai_ci'},
    )

    id: Mapped[int] = mapped_column(mysql.BIGINT(unsigned=True), primary_key=True, autoincrement=True, nullable=False)
    invoice_ref: Mapped[str] = mapped_column(sa.String(40), nullable=False)
    customer_id: Mapped[int] = mapped_column(mysql.BIGINT(unsigned=True), nullable=False)
    currency_code: Mapped[str] = mapped_column(sa.CHAR(3), nullable=False)
    tax_inclusive: Mapped[bool] = mapped_column(sa.Boolean(), nullable=False)
    subtotal: Mapped[Decimal] = mapped_column(sa.Numeric(12, 2), nullable=False)
    discount_total: Mapped[Decimal] = mapped_column(sa.Numeric(12, 2), nullable=False, server_default=sa.text('0'))
    tax_total: Mapped[Decimal] = mapped_column(sa.Numeric(12, 2), nullable=False, server_default=sa.text('0'))
    total: Mapped[Decimal] = mapped_column(sa.Numeric(12, 2), nullable=False)
    status: Mapped[str] = mapped_column(sa.String(20), nullable=False, server_default=sa.text("'DRAFT'"))
    issued_at: Mapped[datetime | None] = mapped_column(mysql.DATETIME(fsp=6), nullable=True)
    due_at: Mapped[datetime | None] = mapped_column(mysql.DATETIME(fsp=6), nullable=True)
    created_by: Mapped[int] = mapped_column(mysql.BIGINT(unsigned=True), nullable=False)
    version_no: Mapped[int] = mapped_column(sa.Integer(), nullable=False, server_default=sa.text("1"))
    created_at: Mapped[datetime] = mapped_column(mysql.DATETIME(fsp=6), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP(6)"))
    lines: Mapped[list["InvoiceLine"]] = relationship(back_populates="invoice", foreign_keys="InvoiceLine.invoice_id", lazy="raise")

    __mapper_args__ = {"version_id_col": version_no}


class InvoiceSource(Base):
    """Orders/jobs billed by an invoice (combined billing is a setting)."""

    __tablename__ = "invoice_sources"
    __table_args__ = (
        sa.UniqueConstraint('invoice_id', 'carpet_order_id', name='uq_invoice_sources_invoice_id_carpet_order_id'),
        sa.UniqueConstraint('invoice_id', 'service_job_id', name='uq_invoice_sources_invoice_id_service_job_id'),
        sa.ForeignKeyConstraint(['invoice_id'], ["invoices.id"], name='fk_invoice_sources_invoice_id'),
        sa.ForeignKeyConstraint(['carpet_order_id'], ["carpet_orders.id"], name='fk_invoice_sources_carpet_order_id'),
        sa.ForeignKeyConstraint(['service_job_id'], ["service_jobs.id"], name='fk_invoice_sources_service_job_id'),
        sa.CheckConstraint('(carpet_order_id IS NULL) <> (service_job_id IS NULL)', name='ck_invoice_sources_subject'),
        sa.Index('ix_invoice_sources_carpet_order_id', 'carpet_order_id'),
        sa.Index('ix_invoice_sources_service_job_id', 'service_job_id'),
        {'mysql_engine': 'InnoDB', 'mysql_charset': 'utf8mb4', 'mysql_collate': 'utf8mb4_0900_ai_ci'},
    )

    id: Mapped[int] = mapped_column(mysql.BIGINT(unsigned=True), primary_key=True, autoincrement=True, nullable=False)
    invoice_id: Mapped[int] = mapped_column(mysql.BIGINT(unsigned=True), nullable=False)
    carpet_order_id: Mapped[int | None] = mapped_column(mysql.BIGINT(unsigned=True), nullable=True)
    service_job_id: Mapped[int | None] = mapped_column(mysql.BIGINT(unsigned=True), nullable=True)


class InvoiceLine(Base):
    """Charge lines."""

    __tablename__ = "invoice_lines"
    __table_args__ = (
        sa.ForeignKeyConstraint(['invoice_id'], ["invoices.id"], name='fk_invoice_lines_invoice_id'),
        sa.ForeignKeyConstraint(['service_id'], ["services.id"], name='fk_invoice_lines_service_id'),
        sa.ForeignKeyConstraint(['carpet_item_id'], ["carpet_items.id"], name='fk_invoice_lines_carpet_item_id'),
        sa.ForeignKeyConstraint(['service_job_line_id'], ["service_job_lines.id"], name='fk_invoice_lines_service_job_line_id'),
        sa.CheckConstraint('quantity > 0 AND unit_price >= 0 AND gross_amount >= 0 AND discount_amount >= 0 AND discount_amount <= gross_amount AND tax_rate >= 0 AND tax_amount >= 0', name='ck_invoice_lines_amounts'),
        sa.CheckConstraint('line_total = gross_amount - discount_amount + CASE WHEN tax_inclusive = 1 THEN 0 ELSE tax_amount END', name='ck_invoice_lines_total'),
        sa.Index('ix_invoice_lines_invoice_id', 'invoice_id'),
        sa.Index('ix_invoice_lines_service_id', 'service_id'),
        sa.Index('ix_invoice_lines_carpet_item_id', 'carpet_item_id'),
        sa.Index('ix_invoice_lines_service_job_line_id', 'service_job_line_id'),
        {'mysql_engine': 'InnoDB', 'mysql_charset': 'utf8mb4', 'mysql_collate': 'utf8mb4_0900_ai_ci'},
    )

    id: Mapped[int] = mapped_column(mysql.BIGINT(unsigned=True), primary_key=True, autoincrement=True, nullable=False)
    invoice_id: Mapped[int] = mapped_column(mysql.BIGINT(unsigned=True), nullable=False)
    line_type: Mapped[str] = mapped_column(sa.String(30), nullable=False)
    service_id: Mapped[int | None] = mapped_column(mysql.BIGINT(unsigned=True), nullable=True)
    carpet_item_id: Mapped[int | None] = mapped_column(mysql.BIGINT(unsigned=True), nullable=True)
    service_job_line_id: Mapped[int | None] = mapped_column(mysql.BIGINT(unsigned=True), nullable=True)
    description_snapshot: Mapped[str] = mapped_column(sa.String(255), nullable=False)
    quantity: Mapped[Decimal] = mapped_column(sa.Numeric(10, 3), nullable=False)
    unit_code: Mapped[str] = mapped_column(sa.String(20), nullable=False)
    unit_price: Mapped[Decimal] = mapped_column(sa.Numeric(12, 2), nullable=False)
    tax_inclusive: Mapped[bool] = mapped_column(sa.Boolean(), nullable=False)
    gross_amount: Mapped[Decimal] = mapped_column(sa.Numeric(12, 2), nullable=False)
    discount_amount: Mapped[Decimal] = mapped_column(sa.Numeric(12, 2), nullable=False, server_default=sa.text('0'))
    discount_reason: Mapped[str | None] = mapped_column(sa.String(255), nullable=True)
    tax_rate: Mapped[Decimal] = mapped_column(sa.Numeric(7, 4), nullable=False)
    tax_amount: Mapped[Decimal] = mapped_column(sa.Numeric(12, 2), nullable=False)
    line_total: Mapped[Decimal] = mapped_column(sa.Numeric(12, 2), nullable=False)
    invoice: Mapped["Invoice"] = relationship(back_populates="lines", foreign_keys=[invoice_id], lazy="raise")


class AdjustmentNote(Base):
    """Credit and debit notes against issued invoices."""

    __tablename__ = "adjustment_notes"
    __table_args__ = (
        sa.UniqueConstraint('note_ref', name='uq_adjustment_notes_note_ref'),
        sa.ForeignKeyConstraint(['invoice_id'], ["invoices.id"], name='fk_adjustment_notes_invoice_id'),
        sa.ForeignKeyConstraint(['created_by'], ["users.id"], name='fk_adjustment_notes_created_by'),
        sa.ForeignKeyConstraint(['approved_by'], ["users.id"], name='fk_adjustment_notes_approved_by'),
        sa.CheckConstraint("note_type IN ('CREDIT','DEBIT')", name='ck_adjustment_notes_type'),
        sa.CheckConstraint('total > 0', name='ck_adjustment_notes_total'),
        sa.CheckConstraint("status IN ('DRAFT','ISSUED')", name='ck_adjustment_notes_status'),
        sa.CheckConstraint("(status = 'DRAFT') = (issued_at IS NULL)", name='ck_adjustment_notes_issued'),
        sa.Index('ix_adjustment_notes_invoice_id', 'invoice_id'),
        sa.Index('ix_adjustment_notes_created_by', 'created_by'),
        sa.Index('ix_adjustment_notes_approved_by', 'approved_by'),
        {'mysql_engine': 'InnoDB', 'mysql_charset': 'utf8mb4', 'mysql_collate': 'utf8mb4_0900_ai_ci'},
    )

    id: Mapped[int] = mapped_column(mysql.BIGINT(unsigned=True), primary_key=True, autoincrement=True, nullable=False)
    note_ref: Mapped[str] = mapped_column(sa.String(40), nullable=False)
    note_type: Mapped[str] = mapped_column(sa.String(10), nullable=False)
    invoice_id: Mapped[int] = mapped_column(mysql.BIGINT(unsigned=True), nullable=False)
    reason: Mapped[str] = mapped_column(sa.String(500), nullable=False)
    total: Mapped[Decimal] = mapped_column(sa.Numeric(12, 2), nullable=False)
    status: Mapped[str] = mapped_column(sa.String(20), nullable=False, server_default=sa.text("'DRAFT'"))
    issued_at: Mapped[datetime | None] = mapped_column(mysql.DATETIME(fsp=6), nullable=True)
    created_by: Mapped[int] = mapped_column(mysql.BIGINT(unsigned=True), nullable=False)
    approved_by: Mapped[int | None] = mapped_column(mysql.BIGINT(unsigned=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(mysql.DATETIME(fsp=6), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP(6)"))


class AdjustmentNoteLine(Base):
    """Note lines."""

    __tablename__ = "adjustment_note_lines"
    __table_args__ = (
        sa.ForeignKeyConstraint(['adjustment_note_id'], ["adjustment_notes.id"], name='fk_adjustment_note_lines_adjustment_note_id'),
        sa.ForeignKeyConstraint(['invoice_line_id'], ["invoice_lines.id"], name='fk_adjustment_note_lines_invoice_line_id'),
        sa.CheckConstraint('amount > 0 AND tax_amount >= 0 AND tax_amount <= amount', name='ck_adjustment_note_lines_amounts'),
        sa.Index('ix_adjustment_note_lines_adjustment_note_id', 'adjustment_note_id'),
        sa.Index('ix_adjustment_note_lines_invoice_line_id', 'invoice_line_id'),
        {'mysql_engine': 'InnoDB', 'mysql_charset': 'utf8mb4', 'mysql_collate': 'utf8mb4_0900_ai_ci'},
    )

    id: Mapped[int] = mapped_column(mysql.BIGINT(unsigned=True), primary_key=True, autoincrement=True, nullable=False)
    adjustment_note_id: Mapped[int] = mapped_column(mysql.BIGINT(unsigned=True), nullable=False)
    invoice_line_id: Mapped[int | None] = mapped_column(mysql.BIGINT(unsigned=True), nullable=True)
    description_snapshot: Mapped[str] = mapped_column(sa.String(255), nullable=False)
    amount: Mapped[Decimal] = mapped_column(sa.Numeric(12, 2), nullable=False)
    tax_amount: Mapped[Decimal] = mapped_column(sa.Numeric(12, 2), nullable=False, server_default=sa.text('0'))


class Payment(Base):
    """Incoming money."""

    __tablename__ = "payments"
    __table_args__ = (
        sa.UniqueConstraint('payment_ref', name='uq_payments_payment_ref'),
        sa.UniqueConstraint('idempotency_key', name='uq_payments_idempotency_key'),
        sa.UniqueConstraint('payment_method', 'provider_reference', name='uq_payments_payment_method_provider_reference'),
        sa.ForeignKeyConstraint(['customer_id'], ["customers.id"], name='fk_payments_customer_id'),
        sa.ForeignKeyConstraint(['recorded_by'], ["users.id"], name='fk_payments_recorded_by'),
        sa.CheckConstraint('amount > 0', name='ck_payments_amount'),
        sa.CheckConstraint("payment_status IN ('PENDING','CONFIRMED','FAILED')", name='ck_payments_status'),
        sa.Index('ix_payments_customer_id_received_at', 'customer_id', 'received_at'),
        sa.Index('ix_payments_recorded_by', 'recorded_by'),
        {'mysql_engine': 'InnoDB', 'mysql_charset': 'utf8mb4', 'mysql_collate': 'utf8mb4_0900_ai_ci'},
    )

    id: Mapped[int] = mapped_column(mysql.BIGINT(unsigned=True), primary_key=True, autoincrement=True, nullable=False)
    payment_ref: Mapped[str] = mapped_column(sa.String(40), nullable=False)
    customer_id: Mapped[int] = mapped_column(mysql.BIGINT(unsigned=True), nullable=False)
    payment_method: Mapped[str] = mapped_column(sa.String(30), nullable=False)
    amount: Mapped[Decimal] = mapped_column(sa.Numeric(12, 2), nullable=False)
    currency_code: Mapped[str] = mapped_column(sa.CHAR(3), nullable=False)
    payment_status: Mapped[str] = mapped_column(sa.String(20), nullable=False, server_default=sa.text("'PENDING'"))
    provider_reference: Mapped[str | None] = mapped_column(sa.String(100), nullable=True)
    phone_snapshot: Mapped[str | None] = mapped_column(sa.String(20), nullable=True)
    received_at: Mapped[datetime | None] = mapped_column(mysql.DATETIME(fsp=6), nullable=True)
    recorded_by: Mapped[int | None] = mapped_column(mysql.BIGINT(unsigned=True), nullable=True)
    idempotency_key: Mapped[str | None] = mapped_column(sa.String(100), nullable=True)
    notes: Mapped[str | None] = mapped_column(sa.Text(), nullable=True)
    version_no: Mapped[int] = mapped_column(sa.Integer(), nullable=False, server_default=sa.text("1"))
    created_at: Mapped[datetime] = mapped_column(mysql.DATETIME(fsp=6), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP(6)"))
    allocations: Mapped[list["PaymentAllocation"]] = relationship(back_populates="payment", foreign_keys="PaymentAllocation.payment_id", lazy="raise")

    __mapper_args__ = {"version_id_col": version_no}


class PaymentStatusHistory(Base):
    """Append-only provider status history."""

    __tablename__ = "payment_status_history"
    __table_args__ = (
        sa.ForeignKeyConstraint(['payment_id'], ["payments.id"], name='fk_payment_status_history_payment_id'),
        sa.ForeignKeyConstraint(['changed_by'], ["users.id"], name='fk_payment_status_history_changed_by'),
        sa.Index('ix_payment_status_history_payment_id', 'payment_id'),
        sa.Index('ix_payment_status_history_changed_by', 'changed_by'),
        {'mysql_engine': 'InnoDB', 'mysql_charset': 'utf8mb4', 'mysql_collate': 'utf8mb4_0900_ai_ci'},
    )

    id: Mapped[int] = mapped_column(mysql.BIGINT(unsigned=True), primary_key=True, autoincrement=True, nullable=False)
    payment_id: Mapped[int] = mapped_column(mysql.BIGINT(unsigned=True), nullable=False)
    from_status: Mapped[str | None] = mapped_column(sa.String(20), nullable=True)
    to_status: Mapped[str] = mapped_column(sa.String(20), nullable=False)
    changed_by: Mapped[int | None] = mapped_column(mysql.BIGINT(unsigned=True), nullable=True)
    reason: Mapped[str | None] = mapped_column(sa.String(500), nullable=True)
    changed_at: Mapped[datetime] = mapped_column(mysql.DATETIME(fsp=6), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP(6)"))


class Refund(Base):
    """Refunds, chargebacks and provider reversals."""

    __tablename__ = "refunds"
    __table_args__ = (
        sa.UniqueConstraint('refund_ref', name='uq_refunds_refund_ref'),
        sa.UniqueConstraint('provider_reference', name='uq_refunds_provider_reference'),
        sa.UniqueConstraint('idempotency_key', name='uq_refunds_idempotency_key'),
        sa.ForeignKeyConstraint(['payment_id'], ["payments.id"], name='fk_refunds_payment_id'),
        sa.ForeignKeyConstraint(['requested_by'], ["users.id"], name='fk_refunds_requested_by'),
        sa.ForeignKeyConstraint(['approved_by'], ["users.id"], name='fk_refunds_approved_by'),
        sa.CheckConstraint('amount > 0', name='ck_refunds_amount'),
        sa.CheckConstraint("refund_type IN ('REFUND','CHARGEBACK','PROVIDER_REVERSAL')", name='ck_refunds_type'),
        sa.CheckConstraint("status IN ('REQUESTED','APPROVED','COMPLETED','REJECTED','FAILED')", name='ck_refunds_status'),
        sa.Index('ix_refunds_payment_id', 'payment_id'),
        sa.Index('ix_refunds_requested_by', 'requested_by'),
        sa.Index('ix_refunds_approved_by', 'approved_by'),
        {'mysql_engine': 'InnoDB', 'mysql_charset': 'utf8mb4', 'mysql_collate': 'utf8mb4_0900_ai_ci'},
    )

    id: Mapped[int] = mapped_column(mysql.BIGINT(unsigned=True), primary_key=True, autoincrement=True, nullable=False)
    refund_ref: Mapped[str] = mapped_column(sa.String(40), nullable=False)
    payment_id: Mapped[int] = mapped_column(mysql.BIGINT(unsigned=True), nullable=False)
    refund_type: Mapped[str] = mapped_column(sa.String(30), nullable=False)
    amount: Mapped[Decimal] = mapped_column(sa.Numeric(12, 2), nullable=False)
    reason: Mapped[str] = mapped_column(sa.String(500), nullable=False)
    status: Mapped[str] = mapped_column(sa.String(20), nullable=False, server_default=sa.text("'REQUESTED'"))
    provider_reference: Mapped[str | None] = mapped_column(sa.String(100), nullable=True)
    idempotency_key: Mapped[str] = mapped_column(sa.String(100), nullable=False)
    requested_by: Mapped[int] = mapped_column(mysql.BIGINT(unsigned=True), nullable=False)
    approved_by: Mapped[int | None] = mapped_column(mysql.BIGINT(unsigned=True), nullable=True)
    processed_at: Mapped[datetime | None] = mapped_column(mysql.DATETIME(fsp=6), nullable=True)
    created_at: Mapped[datetime] = mapped_column(mysql.DATETIME(fsp=6), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP(6)"))


class PaymentAllocation(Base):
    """Signed append-only allocation ledger."""

    __tablename__ = "payment_allocations"
    __table_args__ = (
        sa.UniqueConstraint('idempotency_key', name='uq_payment_allocations_idempotency_key'),
        sa.ForeignKeyConstraint(['payment_id'], ["payments.id"], name='fk_payment_allocations_payment_id'),
        sa.ForeignKeyConstraint(['invoice_id'], ["invoices.id"], name='fk_payment_allocations_invoice_id'),
        sa.ForeignKeyConstraint(['reverses_allocation_id'], ["payment_allocations.id"], name='fk_payment_allocations_reverses_allocation_id'),
        sa.ForeignKeyConstraint(['refund_id'], ["refunds.id"], name='fk_payment_allocations_refund_id'),
        sa.ForeignKeyConstraint(['allocated_by'], ["users.id"], name='fk_payment_allocations_allocated_by'),
        sa.CheckConstraint("(entry_type = 'ALLOCATE' AND amount > 0 AND reverses_allocation_id IS NULL AND refund_id IS NULL) OR (entry_type = 'REVERSAL' AND amount < 0 AND reverses_allocation_id IS NOT NULL AND reason IS NOT NULL)", name='ck_payment_allocations_entry'),
        sa.Index('ix_payment_allocations_invoice_id_payment_id', 'invoice_id', 'payment_id'),
        sa.Index('ix_payment_allocations_payment_id', 'payment_id'),
        sa.Index('ix_payment_allocations_reverses_allocation_id', 'reverses_allocation_id'),
        sa.Index('ix_payment_allocations_refund_id', 'refund_id'),
        sa.Index('ix_payment_allocations_allocated_by', 'allocated_by'),
        {'mysql_engine': 'InnoDB', 'mysql_charset': 'utf8mb4', 'mysql_collate': 'utf8mb4_0900_ai_ci'},
    )

    id: Mapped[int] = mapped_column(mysql.BIGINT(unsigned=True), primary_key=True, autoincrement=True, nullable=False)
    payment_id: Mapped[int] = mapped_column(mysql.BIGINT(unsigned=True), nullable=False)
    invoice_id: Mapped[int] = mapped_column(mysql.BIGINT(unsigned=True), nullable=False)
    entry_type: Mapped[str] = mapped_column(sa.String(10), nullable=False)
    amount: Mapped[Decimal] = mapped_column(sa.Numeric(12, 2), nullable=False)
    reverses_allocation_id: Mapped[int | None] = mapped_column(mysql.BIGINT(unsigned=True), nullable=True)
    refund_id: Mapped[int | None] = mapped_column(mysql.BIGINT(unsigned=True), nullable=True)
    reason: Mapped[str | None] = mapped_column(sa.String(500), nullable=True)
    idempotency_key: Mapped[str] = mapped_column(sa.String(100), nullable=False)
    allocated_by: Mapped[int | None] = mapped_column(mysql.BIGINT(unsigned=True), nullable=True)
    allocated_at: Mapped[datetime] = mapped_column(mysql.DATETIME(fsp=6), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP(6)"))
    payment: Mapped["Payment"] = relationship(back_populates="allocations", foreign_keys=[payment_id], lazy="raise")


class MpesaTransaction(Base):
    """Current reconciliation state of an M-Pesa transaction."""

    __tablename__ = "mpesa_transactions"
    __table_args__ = (
        sa.UniqueConstraint('payment_id', name='uq_mpesa_transactions_payment_id'),
        sa.UniqueConstraint('checkout_request_id', name='uq_mpesa_transactions_checkout_request_id'),
        sa.UniqueConstraint('mpesa_receipt_no', name='uq_mpesa_transactions_mpesa_receipt_no'),
        sa.ForeignKeyConstraint(['payment_id'], ["payments.id"], name='fk_mpesa_transactions_payment_id'),
        sa.CheckConstraint('amount > 0', name='ck_mpesa_transactions_amount'),
        sa.Index('ix_mpesa_transactions_reconciliation_status_created_at', 'reconciliation_status', 'created_at'),
        {'mysql_engine': 'InnoDB', 'mysql_charset': 'utf8mb4', 'mysql_collate': 'utf8mb4_0900_ai_ci'},
    )

    id: Mapped[int] = mapped_column(mysql.BIGINT(unsigned=True), primary_key=True, autoincrement=True, nullable=False)
    payment_id: Mapped[int | None] = mapped_column(mysql.BIGINT(unsigned=True), nullable=True)
    transaction_type: Mapped[str] = mapped_column(sa.String(20), nullable=False)
    merchant_request_id: Mapped[str | None] = mapped_column(sa.String(100), nullable=True)
    checkout_request_id: Mapped[str | None] = mapped_column(sa.String(100), nullable=True)
    mpesa_receipt_no: Mapped[str | None] = mapped_column(sa.String(30), nullable=True)
    account_reference: Mapped[str | None] = mapped_column(sa.String(100), nullable=True)
    phone_e164: Mapped[str] = mapped_column(sa.String(64), nullable=False)
    amount: Mapped[Decimal] = mapped_column(sa.Numeric(12, 2), nullable=False)
    result_code: Mapped[int | None] = mapped_column(sa.Integer(), nullable=True)
    result_description: Mapped[str | None] = mapped_column(sa.String(500), nullable=True)
    reconciliation_status: Mapped[str] = mapped_column(sa.String(30), nullable=False, server_default=sa.text("'UNMATCHED'"))
    created_at: Mapped[datetime] = mapped_column(mysql.DATETIME(fsp=6), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP(6)"))
    updated_at: Mapped[datetime] = mapped_column(mysql.DATETIME(fsp=6), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6)"), server_onupdate=FetchedValue())


class MpesaCallback(Base):
    """Append-only raw callback log."""

    __tablename__ = "mpesa_callbacks"
    __table_args__ = (
        sa.UniqueConstraint('event_key', name='uq_mpesa_callbacks_event_key'),
        sa.Index('ix_mpesa_callbacks_received_at', 'received_at'),
        {'mysql_engine': 'InnoDB', 'mysql_charset': 'utf8mb4', 'mysql_collate': 'utf8mb4_0900_ai_ci'},
    )

    id: Mapped[int] = mapped_column(mysql.BIGINT(unsigned=True), primary_key=True, autoincrement=True, nullable=False)
    callback_type: Mapped[str] = mapped_column(sa.String(40), nullable=False)
    event_key: Mapped[str] = mapped_column(sa.CHAR(64), nullable=False)
    payload_sha256: Mapped[str] = mapped_column(sa.CHAR(64), nullable=False)
    payload_json: Mapped[Any] = mapped_column(sa.JSON(), nullable=False)
    source_ip: Mapped[str | None] = mapped_column(sa.String(45), nullable=True)
    received_at: Mapped[datetime] = mapped_column(mysql.DATETIME(fsp=6), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP(6)"))


class MpesaCallbackProcessing(Base):
    """Append-only processing attempts."""

    __tablename__ = "mpesa_callback_processing"
    __table_args__ = (
        sa.UniqueConstraint('callback_id', 'attempt_no', name='uq_mpesa_callback_processing_callback_id_attempt_no'),
        sa.ForeignKeyConstraint(['callback_id'], ["mpesa_callbacks.id"], name='fk_mpesa_callback_processing_callback_id'),
        sa.ForeignKeyConstraint(['mpesa_transaction_id'], ["mpesa_transactions.id"], name='fk_mpesa_callback_processing_mpesa_transaction_id'),
        sa.Index('ix_mpesa_callback_processing_mpesa_transaction_id', 'mpesa_transaction_id'),
        {'mysql_engine': 'InnoDB', 'mysql_charset': 'utf8mb4', 'mysql_collate': 'utf8mb4_0900_ai_ci'},
    )

    id: Mapped[int] = mapped_column(mysql.BIGINT(unsigned=True), primary_key=True, autoincrement=True, nullable=False)
    callback_id: Mapped[int] = mapped_column(mysql.BIGINT(unsigned=True), nullable=False)
    attempt_no: Mapped[int] = mapped_column(sa.Integer(), nullable=False)
    mpesa_transaction_id: Mapped[int | None] = mapped_column(mysql.BIGINT(unsigned=True), nullable=True)
    outcome: Mapped[str] = mapped_column(sa.String(30), nullable=False)
    error_message: Mapped[str | None] = mapped_column(sa.String(500), nullable=True)
    processed_at: Mapped[datetime] = mapped_column(mysql.DATETIME(fsp=6), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP(6)"))
