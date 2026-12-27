"""ORM models: logistics domain."""
from __future__ import annotations

from datetime import date, datetime, time
from decimal import Decimal
from typing import Any

import sqlalchemy as sa
from sqlalchemy.dialects import mysql
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.schema import FetchedValue

from app.db.base import Base


class Collection(Base):
    """Physical receipt of carpets."""

    __tablename__ = "collections"
    __table_args__ = (
        sa.UniqueConstraint('id', 'carpet_order_id', name='uq_collections_id_carpet_order_id'),
        sa.ForeignKeyConstraint(['carpet_order_id'], ["carpet_orders.id"], name='fk_collections_carpet_order_id'),
        sa.ForeignKeyConstraint(['dispatch_id'], ["pickup_dispatches.id"], name='fk_collections_dispatch_id'),
        sa.ForeignKeyConstraint(['collected_by'], ["users.id"], name='fk_collections_collected_by'),
        sa.Index('ix_collections_carpet_order_id', 'carpet_order_id'),
        sa.Index('ix_collections_dispatch_id', 'dispatch_id'),
        sa.Index('ix_collections_collected_by', 'collected_by'),
        {'mysql_engine': 'InnoDB', 'mysql_charset': 'utf8mb4', 'mysql_collate': 'utf8mb4_0900_ai_ci'},
    )

    id: Mapped[int] = mapped_column(mysql.BIGINT(unsigned=True), primary_key=True, autoincrement=True, nullable=False)
    carpet_order_id: Mapped[int] = mapped_column(mysql.BIGINT(unsigned=True), nullable=False)
    dispatch_id: Mapped[int | None] = mapped_column(mysql.BIGINT(unsigned=True), nullable=True)
    collected_by: Mapped[int] = mapped_column(mysql.BIGINT(unsigned=True), nullable=False)
    collected_at: Mapped[datetime] = mapped_column(mysql.DATETIME(fsp=6), nullable=False)
    collection_notes: Mapped[str | None] = mapped_column(sa.Text(), nullable=True)


class CollectionItem(Base):
    """Carpets received in a collection; each carpet once."""

    __tablename__ = "collection_items"
    __table_args__ = (
        sa.UniqueConstraint('carpet_item_id', name='uq_collection_items_carpet_item_id'),
        sa.ForeignKeyConstraint(['collection_id', 'carpet_order_id'], ['collections.id', 'collections.carpet_order_id'], name='fk_collection_items_collection_id_carpet_order_id'),
        sa.ForeignKeyConstraint(['carpet_item_id', 'carpet_order_id'], ['carpet_items.id', 'carpet_items.carpet_order_id'], name='fk_collection_items_carpet_item_id_carpet_order_id'),
        {'mysql_engine': 'InnoDB', 'mysql_charset': 'utf8mb4', 'mysql_collate': 'utf8mb4_0900_ai_ci'},
    )

    collection_id: Mapped[int] = mapped_column(mysql.BIGINT(unsigned=True), primary_key=True, autoincrement=False, nullable=False)
    carpet_item_id: Mapped[int] = mapped_column(mysql.BIGINT(unsigned=True), primary_key=True, autoincrement=False, nullable=False)
    carpet_order_id: Mapped[int] = mapped_column(mysql.BIGINT(unsigned=True), nullable=False)


class Delivery(Base):
    """Delivery or customer collection."""

    __tablename__ = "deliveries"
    __table_args__ = (
        sa.UniqueConstraint('delivery_ref', name='uq_deliveries_delivery_ref'),
        sa.UniqueConstraint('id', 'carpet_order_id', name='uq_deliveries_id_carpet_order_id'),
        sa.ForeignKeyConstraint(['carpet_order_id'], ["carpet_orders.id"], name='fk_deliveries_carpet_order_id'),
        sa.ForeignKeyConstraint(['assigned_user_id'], ["users.id"], name='fk_deliveries_assigned_user_id'),
        sa.Index('ix_deliveries_carpet_order_id', 'carpet_order_id'),
        sa.Index('ix_deliveries_assigned_user_id', 'assigned_user_id'),
        {'mysql_engine': 'InnoDB', 'mysql_charset': 'utf8mb4', 'mysql_collate': 'utf8mb4_0900_ai_ci'},
    )

    id: Mapped[int] = mapped_column(mysql.BIGINT(unsigned=True), primary_key=True, autoincrement=True, nullable=False)
    delivery_ref: Mapped[str] = mapped_column(sa.String(40), nullable=False)
    carpet_order_id: Mapped[int] = mapped_column(mysql.BIGINT(unsigned=True), nullable=False)
    fulfillment_method: Mapped[str] = mapped_column(sa.String(30), nullable=False)
    assigned_user_id: Mapped[int | None] = mapped_column(mysql.BIGINT(unsigned=True), nullable=True)
    recipient_name: Mapped[str | None] = mapped_column(sa.String(150), nullable=True)
    recipient_phone: Mapped[str | None] = mapped_column(sa.String(20), nullable=True)
    destination_snapshot: Mapped[str | None] = mapped_column(sa.Text(), nullable=True)
    dispatched_at: Mapped[datetime | None] = mapped_column(mysql.DATETIME(fsp=6), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(mysql.DATETIME(fsp=6), nullable=True)
    delivery_status: Mapped[str] = mapped_column(sa.String(30), nullable=False)
    proof_reference: Mapped[str | None] = mapped_column(sa.String(255), nullable=True)
    notes: Mapped[str | None] = mapped_column(sa.Text(), nullable=True)


class DeliveryItem(Base):
    """Planned items per delivery attempt."""

    __tablename__ = "delivery_items"
    __table_args__ = (
        sa.ForeignKeyConstraint(['delivery_id', 'carpet_order_id'], ['deliveries.id', 'deliveries.carpet_order_id'], name='fk_delivery_items_delivery_id_carpet_order_id'),
        sa.ForeignKeyConstraint(['carpet_item_id', 'carpet_order_id'], ['carpet_items.id', 'carpet_items.carpet_order_id'], name='fk_delivery_items_carpet_item_id_carpet_order_id'),
        sa.Index('ix_delivery_items_carpet_item_id_carpet_order_id', 'carpet_item_id', 'carpet_order_id'),
        {'mysql_engine': 'InnoDB', 'mysql_charset': 'utf8mb4', 'mysql_collate': 'utf8mb4_0900_ai_ci'},
    )

    delivery_id: Mapped[int] = mapped_column(mysql.BIGINT(unsigned=True), primary_key=True, autoincrement=False, nullable=False)
    carpet_item_id: Mapped[int] = mapped_column(mysql.BIGINT(unsigned=True), primary_key=True, autoincrement=False, nullable=False)
    carpet_order_id: Mapped[int] = mapped_column(mysql.BIGINT(unsigned=True), nullable=False)


class CarpetRelease(Base):
    """Actual releases; one active release per carpet."""

    __tablename__ = "carpet_releases"
    __table_args__ = (
        sa.UniqueConstraint('active_item_id', name='uq_carpet_releases_active_item_id'),
        sa.ForeignKeyConstraint(['released_by'], ["users.id"], name='fk_carpet_releases_released_by'),
        sa.ForeignKeyConstraint(['voided_by'], ["users.id"], name='fk_carpet_releases_voided_by'),
        sa.ForeignKeyConstraint(['delivery_id', 'carpet_item_id'], ['delivery_items.delivery_id', 'delivery_items.carpet_item_id'], name='fk_carpet_releases_delivery_id_carpet_item_id'),
        sa.CheckConstraint('(voided_at IS NULL) = (void_reason IS NULL)', name='ck_carpet_releases_void'),
        sa.Index('ix_carpet_releases_released_by', 'released_by'),
        sa.Index('ix_carpet_releases_voided_by', 'voided_by'),
        sa.Index('ix_carpet_releases_delivery_id_carpet_item_id', 'delivery_id', 'carpet_item_id'),
        {'mysql_engine': 'InnoDB', 'mysql_charset': 'utf8mb4', 'mysql_collate': 'utf8mb4_0900_ai_ci'},
    )

    id: Mapped[int] = mapped_column(mysql.BIGINT(unsigned=True), primary_key=True, autoincrement=True, nullable=False)
    delivery_id: Mapped[int] = mapped_column(mysql.BIGINT(unsigned=True), nullable=False)
    carpet_item_id: Mapped[int] = mapped_column(mysql.BIGINT(unsigned=True), nullable=False)
    released_by: Mapped[int] = mapped_column(mysql.BIGINT(unsigned=True), nullable=False)
    released_at: Mapped[datetime] = mapped_column(mysql.DATETIME(fsp=6), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP(6)"))
    override_reason: Mapped[str | None] = mapped_column(sa.String(500), nullable=True)
    voided_at: Mapped[datetime | None] = mapped_column(mysql.DATETIME(fsp=6), nullable=True)
    voided_by: Mapped[int | None] = mapped_column(mysql.BIGINT(unsigned=True), nullable=True)
    void_reason: Mapped[str | None] = mapped_column(sa.String(500), nullable=True)
    active_item_id: Mapped[int | None] = mapped_column(mysql.BIGINT(unsigned=True), sa.Computed('CASE WHEN voided_at IS NULL THEN carpet_item_id END', persisted=True), nullable=True)
