"""ORM models: carpet domain."""
from __future__ import annotations

from datetime import date, datetime, time
from decimal import Decimal
from typing import Any

import sqlalchemy as sa
from sqlalchemy.dialects import mysql
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.schema import FetchedValue

from app.db.base import Base


class CarpetOrder(Base):
    """Order containing carpet items."""

    __tablename__ = "carpet_orders"
    __table_args__ = (
        sa.UniqueConstraint('order_ref', name='uq_carpet_orders_order_ref'),
        sa.ForeignKeyConstraint(['customer_id'], ["customers.id"], name='fk_carpet_orders_customer_id'),
        sa.ForeignKeyConstraint(['pickup_request_id'], ["pickup_requests.id"], name='fk_carpet_orders_pickup_request_id'),
        sa.ForeignKeyConstraint(['created_by'], ["users.id"], name='fk_carpet_orders_created_by'),
        sa.Index('ix_carpet_orders_customer_id_created_at', 'customer_id', 'created_at'),
        sa.Index('ix_carpet_orders_pickup_request_id', 'pickup_request_id'),
        sa.Index('ix_carpet_orders_created_by', 'created_by'),
        {'mysql_engine': 'InnoDB', 'mysql_charset': 'utf8mb4', 'mysql_collate': 'utf8mb4_0900_ai_ci'},
    )

    id: Mapped[int] = mapped_column(mysql.BIGINT(unsigned=True), primary_key=True, autoincrement=True, nullable=False)
    order_ref: Mapped[str] = mapped_column(sa.String(40), nullable=False)
    customer_id: Mapped[int] = mapped_column(mysql.BIGINT(unsigned=True), nullable=False)
    source_code: Mapped[str] = mapped_column(sa.String(30), nullable=False)
    pickup_request_id: Mapped[int | None] = mapped_column(mysql.BIGINT(unsigned=True), nullable=True)
    fulfillment_method: Mapped[str] = mapped_column(sa.String(30), nullable=False)
    order_status: Mapped[str] = mapped_column(sa.String(30), nullable=False)
    received_at: Mapped[datetime | None] = mapped_column(mysql.DATETIME(fsp=6), nullable=True)
    notes: Mapped[str | None] = mapped_column(sa.Text(), nullable=True)
    created_by: Mapped[int] = mapped_column(mysql.BIGINT(unsigned=True), nullable=False)
    version_no: Mapped[int] = mapped_column(sa.Integer(), nullable=False, server_default=sa.text("1"))
    created_at: Mapped[datetime] = mapped_column(mysql.DATETIME(fsp=6), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP(6)"))
    updated_at: Mapped[datetime] = mapped_column(mysql.DATETIME(fsp=6), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6)"), server_onupdate=FetchedValue())
    items: Mapped[list["CarpetItem"]] = relationship(back_populates="order", foreign_keys="CarpetItem.carpet_order_id", lazy="raise")

    __mapper_args__ = {"version_id_col": version_no}


class CarpetItem(Base):
    """Individually tracked carpet."""

    __tablename__ = "carpet_items"
    __table_args__ = (
        sa.UniqueConstraint('item_ref', name='uq_carpet_items_item_ref'),
        sa.UniqueConstraint('id', 'carpet_order_id', name='uq_carpet_items_id_carpet_order_id'),
        sa.ForeignKeyConstraint(['carpet_order_id'], ["carpet_orders.id"], name='fk_carpet_items_carpet_order_id'),
        sa.ForeignKeyConstraint(['assigned_user_id'], ["users.id"], name='fk_carpet_items_assigned_user_id'),
        sa.Index('ix_carpet_items_carpet_order_id_item_status', 'carpet_order_id', 'item_status'),
        sa.Index('ix_carpet_items_item_status_ready_notified_at', 'item_status', 'ready_notified_at'),
        sa.Index('ix_carpet_items_assigned_user_id', 'assigned_user_id'),
        {'mysql_engine': 'InnoDB', 'mysql_charset': 'utf8mb4', 'mysql_collate': 'utf8mb4_0900_ai_ci'},
    )

    id: Mapped[int] = mapped_column(mysql.BIGINT(unsigned=True), primary_key=True, autoincrement=True, nullable=False)
    item_ref: Mapped[str] = mapped_column(sa.String(40), nullable=False)
    carpet_order_id: Mapped[int] = mapped_column(mysql.BIGINT(unsigned=True), nullable=False)
    description: Mapped[str | None] = mapped_column(sa.String(500), nullable=True)
    item_status: Mapped[str] = mapped_column(sa.String(30), nullable=False)
    measured_at: Mapped[datetime | None] = mapped_column(mysql.DATETIME(fsp=6), nullable=True)
    ready_at: Mapped[datetime | None] = mapped_column(mysql.DATETIME(fsp=6), nullable=True)
    ready_notified_at: Mapped[datetime | None] = mapped_column(mysql.DATETIME(fsp=6), nullable=True)
    released_at: Mapped[datetime | None] = mapped_column(mysql.DATETIME(fsp=6), nullable=True)
    assigned_user_id: Mapped[int | None] = mapped_column(mysql.BIGINT(unsigned=True), nullable=True)
    version_no: Mapped[int] = mapped_column(sa.Integer(), nullable=False, server_default=sa.text("1"))
    created_at: Mapped[datetime] = mapped_column(mysql.DATETIME(fsp=6), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP(6)"))
    updated_at: Mapped[datetime] = mapped_column(mysql.DATETIME(fsp=6), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6)"), server_onupdate=FetchedValue())
    order: Mapped["CarpetOrder"] = relationship(back_populates="items", foreign_keys=[carpet_order_id], lazy="raise")
    measurements: Mapped[list["CarpetMeasurement"]] = relationship(back_populates="item", foreign_keys="CarpetMeasurement.carpet_item_id", lazy="raise")

    __mapper_args__ = {"version_id_col": version_no}


class CarpetItemService(Base):
    """Services ordered for a carpet item."""

    __tablename__ = "carpet_item_services"
    __table_args__ = (
        sa.UniqueConstraint('carpet_item_id', 'service_id', name='uq_carpet_item_services_carpet_item_id_service_id'),
        sa.ForeignKeyConstraint(['carpet_item_id'], ["carpet_items.id"], name='fk_carpet_item_services_carpet_item_id'),
        sa.ForeignKeyConstraint(['service_id'], ["services.id"], name='fk_carpet_item_services_service_id'),
        sa.ForeignKeyConstraint(['added_by'], ["users.id"], name='fk_carpet_item_services_added_by'),
        sa.CheckConstraint("status IN ('ACTIVE','CANCELLED')", name='ck_carpet_item_services_status'),
        sa.Index('ix_carpet_item_services_service_id', 'service_id'),
        sa.Index('ix_carpet_item_services_added_by', 'added_by'),
        {'mysql_engine': 'InnoDB', 'mysql_charset': 'utf8mb4', 'mysql_collate': 'utf8mb4_0900_ai_ci'},
    )

    id: Mapped[int] = mapped_column(mysql.BIGINT(unsigned=True), primary_key=True, autoincrement=True, nullable=False)
    carpet_item_id: Mapped[int] = mapped_column(mysql.BIGINT(unsigned=True), nullable=False)
    service_id: Mapped[int] = mapped_column(mysql.BIGINT(unsigned=True), nullable=False)
    service_name_snapshot: Mapped[str] = mapped_column(sa.String(150), nullable=False)
    status: Mapped[str] = mapped_column(sa.String(20), nullable=False, server_default=sa.text("'ACTIVE'"))
    added_by: Mapped[int] = mapped_column(mysql.BIGINT(unsigned=True), nullable=False)
    added_at: Mapped[datetime] = mapped_column(mysql.DATETIME(fsp=6), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP(6)"))


class CarpetMeasurement(Base):
    """Immutable measurement revisions."""

    __tablename__ = "carpet_measurements"
    __table_args__ = (
        sa.UniqueConstraint('carpet_item_id', 'revision_no', name='uq_carpet_measurements_carpet_item_id_revision_no'),
        sa.ForeignKeyConstraint(['carpet_item_id'], ["carpet_items.id"], name='fk_carpet_measurements_carpet_item_id'),
        sa.ForeignKeyConstraint(['measured_by'], ["users.id"], name='fk_carpet_measurements_measured_by'),
        sa.CheckConstraint('length_m > 0 AND width_m > 0 AND area_sqm > 0', name='ck_carpet_measurements_positive'),
        sa.CheckConstraint('revision_no = 1 OR correction_reason IS NOT NULL', name='ck_carpet_measurements_revision'),
        sa.Index('ix_carpet_measurements_measured_by', 'measured_by'),
        {'mysql_engine': 'InnoDB', 'mysql_charset': 'utf8mb4', 'mysql_collate': 'utf8mb4_0900_ai_ci'},
    )

    id: Mapped[int] = mapped_column(mysql.BIGINT(unsigned=True), primary_key=True, autoincrement=True, nullable=False)
    carpet_item_id: Mapped[int] = mapped_column(mysql.BIGINT(unsigned=True), nullable=False)
    revision_no: Mapped[int] = mapped_column(sa.Integer(), nullable=False)
    length_m: Mapped[Decimal] = mapped_column(sa.Numeric(9, 3), nullable=False)
    width_m: Mapped[Decimal] = mapped_column(sa.Numeric(9, 3), nullable=False)
    area_sqm: Mapped[Decimal] = mapped_column(sa.Numeric(10, 4), nullable=False)
    rounding_rule_code: Mapped[str] = mapped_column(sa.String(40), nullable=False)
    measured_by: Mapped[int] = mapped_column(mysql.BIGINT(unsigned=True), nullable=False)
    measured_at: Mapped[datetime] = mapped_column(mysql.DATETIME(fsp=6), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP(6)"))
    correction_reason: Mapped[str | None] = mapped_column(sa.String(500), nullable=True)
    item: Mapped["CarpetItem"] = relationship(back_populates="measurements", foreign_keys=[carpet_item_id], lazy="raise")


class ConditionRecord(Base):
    """Condition assessments."""

    __tablename__ = "condition_records"
    __table_args__ = (
        sa.ForeignKeyConstraint(['carpet_item_id'], ["carpet_items.id"], name='fk_condition_records_carpet_item_id'),
        sa.ForeignKeyConstraint(['recorded_by'], ["users.id"], name='fk_condition_records_recorded_by'),
        sa.Index('ix_condition_records_carpet_item_id', 'carpet_item_id'),
        sa.Index('ix_condition_records_recorded_by', 'recorded_by'),
        {'mysql_engine': 'InnoDB', 'mysql_charset': 'utf8mb4', 'mysql_collate': 'utf8mb4_0900_ai_ci'},
    )

    id: Mapped[int] = mapped_column(mysql.BIGINT(unsigned=True), primary_key=True, autoincrement=True, nullable=False)
    carpet_item_id: Mapped[int] = mapped_column(mysql.BIGINT(unsigned=True), nullable=False)
    record_type: Mapped[str] = mapped_column(sa.String(30), nullable=False)
    notes: Mapped[str | None] = mapped_column(sa.Text(), nullable=True)
    recorded_by: Mapped[int] = mapped_column(mysql.BIGINT(unsigned=True), nullable=False)
    recorded_at: Mapped[datetime] = mapped_column(mysql.DATETIME(fsp=6), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP(6)"))
    is_required_for_cleaning: Mapped[bool] = mapped_column(sa.Boolean(), nullable=False, server_default=sa.text('0'))


class ConditionRecordFile(Base):
    """Evidence files."""

    __tablename__ = "condition_record_files"
    __table_args__ = (
        sa.ForeignKeyConstraint(['condition_record_id'], ["condition_records.id"], name='fk_condition_record_files_condition_record_id'),
        sa.ForeignKeyConstraint(['file_asset_id'], ["file_assets.id"], name='fk_condition_record_files_file_asset_id'),
        sa.Index('ix_condition_record_files_file_asset_id', 'file_asset_id'),
        {'mysql_engine': 'InnoDB', 'mysql_charset': 'utf8mb4', 'mysql_collate': 'utf8mb4_0900_ai_ci'},
    )

    condition_record_id: Mapped[int] = mapped_column(mysql.BIGINT(unsigned=True), primary_key=True, autoincrement=False, nullable=False)
    file_asset_id: Mapped[int] = mapped_column(mysql.BIGINT(unsigned=True), primary_key=True, autoincrement=False, nullable=False)
    sort_order: Mapped[int] = mapped_column(sa.Integer(), nullable=False, server_default=sa.text('0'))


class CarpetStatusHistory(Base):
    """Append-only item workflow."""

    __tablename__ = "carpet_status_history"
    __table_args__ = (
        sa.ForeignKeyConstraint(['carpet_item_id'], ["carpet_items.id"], name='fk_carpet_status_history_carpet_item_id'),
        sa.ForeignKeyConstraint(['changed_by'], ["users.id"], name='fk_carpet_status_history_changed_by'),
        sa.Index('ix_carpet_status_history_carpet_item_id', 'carpet_item_id'),
        sa.Index('ix_carpet_status_history_changed_by', 'changed_by'),
        {'mysql_engine': 'InnoDB', 'mysql_charset': 'utf8mb4', 'mysql_collate': 'utf8mb4_0900_ai_ci'},
    )

    id: Mapped[int] = mapped_column(mysql.BIGINT(unsigned=True), primary_key=True, autoincrement=True, nullable=False)
    carpet_item_id: Mapped[int] = mapped_column(mysql.BIGINT(unsigned=True), nullable=False)
    from_status: Mapped[str | None] = mapped_column(sa.String(30), nullable=True)
    to_status: Mapped[str] = mapped_column(sa.String(30), nullable=False)
    changed_by: Mapped[int] = mapped_column(mysql.BIGINT(unsigned=True), nullable=False)
    reason: Mapped[str | None] = mapped_column(sa.String(500), nullable=True)
    changed_at: Mapped[datetime] = mapped_column(mysql.DATETIME(fsp=6), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP(6)"))
