"""ORM models: storage domain."""
from __future__ import annotations

from datetime import date, datetime, time
from decimal import Decimal
from typing import Any

import sqlalchemy as sa
from sqlalchemy.dialects import mysql
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.schema import FetchedValue

from app.db.base import Base


class StoragePolicy(Base):
    """Configurable storage-fee policy."""

    __tablename__ = "storage_policies"
    __table_args__ = (
        sa.CheckConstraint('grace_calendar_days >= 0 AND daily_fee >= 0', name='ck_storage_policies_values'),
        sa.CheckConstraint("charge_scope IN ('ITEM','ORDER')", name='ck_storage_policies_scope'),
        {'mysql_engine': 'InnoDB', 'mysql_charset': 'utf8mb4', 'mysql_collate': 'utf8mb4_0900_ai_ci'},
    )

    id: Mapped[int] = mapped_column(mysql.BIGINT(unsigned=True), primary_key=True, autoincrement=True, nullable=False)
    policy_name: Mapped[str] = mapped_column(sa.String(100), nullable=False)
    grace_calendar_days: Mapped[int] = mapped_column(sa.Integer(), nullable=False)
    daily_fee: Mapped[Decimal] = mapped_column(sa.Numeric(12, 2), nullable=False)
    charge_scope: Mapped[str] = mapped_column(sa.String(10), nullable=False)
    timezone_name: Mapped[str] = mapped_column(sa.String(64), nullable=False)
    effective_from: Mapped[date] = mapped_column(sa.Date(), nullable=False)
    effective_to: Mapped[date | None] = mapped_column(sa.Date(), nullable=True)
    is_active: Mapped[bool] = mapped_column(sa.Boolean(), nullable=False, server_default=sa.text('0'))


class StoragePolicySnapshot(Base):
    """Immutable policy applied to one item or order."""

    __tablename__ = "storage_policy_snapshots"
    __table_args__ = (
        sa.UniqueConstraint('scope_key', name='uq_storage_policy_snapshots_scope_key'),
        sa.ForeignKeyConstraint(['storage_policy_id'], ["storage_policies.id"], name='fk_storage_policy_snapshots_storage_policy_id'),
        sa.ForeignKeyConstraint(['carpet_order_id'], ["carpet_orders.id"], name='fk_storage_policy_snapshots_carpet_order_id'),
        sa.ForeignKeyConstraint(['carpet_item_id', 'carpet_order_id'], ['carpet_items.id', 'carpet_items.carpet_order_id'], name='fk_storage_policy_snapshots_carpet_item_id_carpet_order_id'),
        sa.CheckConstraint("(charge_scope_snapshot = 'ITEM' AND carpet_item_id IS NOT NULL) OR (charge_scope_snapshot = 'ORDER' AND carpet_item_id IS NULL)", name='ck_storage_policy_snapshots_scope'),
        sa.CheckConstraint('accrual_start_local_date > grace_end_local_date', name='ck_storage_policy_snapshots_dates'),
        sa.Index('ix_storage_policy_snapshots_storage_policy_id', 'storage_policy_id'),
        sa.Index('ix_storage_policy_snapshots_carpet_order_id', 'carpet_order_id'),
        sa.Index('ix_storage_policy_snapshots_carpet_item_id_carpet_order_id', 'carpet_item_id', 'carpet_order_id'),
        {'mysql_engine': 'InnoDB', 'mysql_charset': 'utf8mb4', 'mysql_collate': 'utf8mb4_0900_ai_ci'},
    )

    id: Mapped[int] = mapped_column(mysql.BIGINT(unsigned=True), primary_key=True, autoincrement=True, nullable=False)
    storage_policy_id: Mapped[int] = mapped_column(mysql.BIGINT(unsigned=True), nullable=False)
    carpet_order_id: Mapped[int] = mapped_column(mysql.BIGINT(unsigned=True), nullable=False)
    carpet_item_id: Mapped[int | None] = mapped_column(mysql.BIGINT(unsigned=True), nullable=True)
    grace_days_snapshot: Mapped[int] = mapped_column(sa.Integer(), nullable=False)
    daily_fee_snapshot: Mapped[Decimal] = mapped_column(sa.Numeric(12, 2), nullable=False)
    charge_scope_snapshot: Mapped[str] = mapped_column(sa.String(10), nullable=False)
    timezone_snapshot: Mapped[str] = mapped_column(sa.String(64), nullable=False)
    clock_started_at: Mapped[datetime] = mapped_column(mysql.DATETIME(fsp=6), nullable=False)
    grace_end_local_date: Mapped[date] = mapped_column(sa.Date(), nullable=False)
    accrual_start_local_date: Mapped[date] = mapped_column(sa.Date(), nullable=False)
    created_at: Mapped[datetime] = mapped_column(mysql.DATETIME(fsp=6), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP(6)"))
    scope_key: Mapped[str] = mapped_column(sa.String(40), sa.Computed("CASE WHEN charge_scope_snapshot = 'ITEM' THEN CONCAT('ITEM-', carpet_item_id) ELSE CONCAT('ORDER-', carpet_order_id) END", persisted=True), nullable=False)


class StorageAccrual(Base):
    """One charge per snapshot per day."""

    __tablename__ = "storage_accruals"
    __table_args__ = (
        sa.UniqueConstraint('policy_snapshot_id', 'billing_date', name='uq_storage_accruals_policy_snapshot_id_billing_date'),
        sa.ForeignKeyConstraint(['policy_snapshot_id'], ["storage_policy_snapshots.id"], name='fk_storage_accruals_policy_snapshot_id'),
        sa.CheckConstraint('amount >= 0', name='ck_storage_accruals_amount'),
        sa.Index('ix_storage_accruals_billing_date', 'billing_date'),
        {'mysql_engine': 'InnoDB', 'mysql_charset': 'utf8mb4', 'mysql_collate': 'utf8mb4_0900_ai_ci'},
    )

    id: Mapped[int] = mapped_column(mysql.BIGINT(unsigned=True), primary_key=True, autoincrement=True, nullable=False)
    policy_snapshot_id: Mapped[int] = mapped_column(mysql.BIGINT(unsigned=True), nullable=False)
    billing_date: Mapped[date] = mapped_column(sa.Date(), nullable=False)
    amount: Mapped[Decimal] = mapped_column(sa.Numeric(12, 2), nullable=False)
    created_at: Mapped[datetime] = mapped_column(mysql.DATETIME(fsp=6), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP(6)"))


class StorageAccrualInvoicing(Base):
    """Records that an accrual was billed, once."""

    __tablename__ = "storage_accrual_invoicings"
    __table_args__ = (
        sa.ForeignKeyConstraint(['accrual_id'], ["storage_accruals.id"], name='fk_storage_accrual_invoicings_accrual_id'),
        sa.ForeignKeyConstraint(['invoice_line_id'], ["invoice_lines.id"], name='fk_storage_accrual_invoicings_invoice_line_id'),
        sa.Index('ix_storage_accrual_invoicings_invoice_line_id', 'invoice_line_id'),
        {'mysql_engine': 'InnoDB', 'mysql_charset': 'utf8mb4', 'mysql_collate': 'utf8mb4_0900_ai_ci'},
    )

    accrual_id: Mapped[int] = mapped_column(mysql.BIGINT(unsigned=True), primary_key=True, autoincrement=False, nullable=False)
    invoice_line_id: Mapped[int] = mapped_column(mysql.BIGINT(unsigned=True), nullable=False)
    created_at: Mapped[datetime] = mapped_column(mysql.DATETIME(fsp=6), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP(6)"))
