"""ORM models: pickup domain."""
from __future__ import annotations

from datetime import date, datetime, time
from decimal import Decimal
from typing import Any

import sqlalchemy as sa
from sqlalchemy.dialects import mysql
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.schema import FetchedValue

from app.db.base import Base


class PickupRequest(Base):
    """Collection requests."""

    __tablename__ = "pickup_requests"
    __table_args__ = (
        sa.UniqueConstraint('request_ref', name='uq_pickup_requests_request_ref'),
        sa.ForeignKeyConstraint(['customer_id'], ["customers.id"], name='fk_pickup_requests_customer_id'),
        sa.ForeignKeyConstraint(['confirmed_by'], ["users.id"], name='fk_pickup_requests_confirmed_by'),
        sa.Index('ix_pickup_requests_status_preferred_date', 'status', 'preferred_date'),
        sa.Index('ix_pickup_requests_customer_id', 'customer_id'),
        sa.Index('ix_pickup_requests_confirmed_by', 'confirmed_by'),
        {'mysql_engine': 'InnoDB', 'mysql_charset': 'utf8mb4', 'mysql_collate': 'utf8mb4_0900_ai_ci'},
    )

    id: Mapped[int] = mapped_column(mysql.BIGINT(unsigned=True), primary_key=True, autoincrement=True, nullable=False)
    request_ref: Mapped[str] = mapped_column(sa.String(40), nullable=False)
    customer_id: Mapped[int | None] = mapped_column(mysql.BIGINT(unsigned=True), nullable=True)
    customer_name_snapshot: Mapped[str] = mapped_column(sa.String(150), nullable=False)
    phone_snapshot: Mapped[str] = mapped_column(sa.String(20), nullable=False)
    pickup_address_text: Mapped[str] = mapped_column(sa.Text(), nullable=False)
    preferred_date: Mapped[date] = mapped_column(sa.Date(), nullable=False)
    estimated_item_count: Mapped[int | None] = mapped_column(sa.Integer(), nullable=True)
    instructions: Mapped[str | None] = mapped_column(sa.Text(), nullable=True)
    status: Mapped[str] = mapped_column(sa.String(30), nullable=False)
    availability_confirmed_at: Mapped[datetime | None] = mapped_column(mysql.DATETIME(fsp=6), nullable=True)
    confirmed_by: Mapped[int | None] = mapped_column(mysql.BIGINT(unsigned=True), nullable=True)
    confirmation_channel: Mapped[str | None] = mapped_column(sa.String(20), nullable=True)
    created_at: Mapped[datetime] = mapped_column(mysql.DATETIME(fsp=6), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP(6)"))


class PickupRequestEvent(Base):
    """Append-only request history."""

    __tablename__ = "pickup_request_events"
    __table_args__ = (
        sa.ForeignKeyConstraint(['pickup_request_id'], ["pickup_requests.id"], name='fk_pickup_request_events_pickup_request_id'),
        sa.ForeignKeyConstraint(['actor_user_id'], ["users.id"], name='fk_pickup_request_events_actor_user_id'),
        sa.Index('ix_pickup_request_events_pickup_request_id', 'pickup_request_id'),
        sa.Index('ix_pickup_request_events_actor_user_id', 'actor_user_id'),
        {'mysql_engine': 'InnoDB', 'mysql_charset': 'utf8mb4', 'mysql_collate': 'utf8mb4_0900_ai_ci'},
    )

    id: Mapped[int] = mapped_column(mysql.BIGINT(unsigned=True), primary_key=True, autoincrement=True, nullable=False)
    pickup_request_id: Mapped[int] = mapped_column(mysql.BIGINT(unsigned=True), nullable=False)
    event_type: Mapped[str] = mapped_column(sa.String(40), nullable=False)
    event_at: Mapped[datetime] = mapped_column(mysql.DATETIME(fsp=6), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP(6)"))
    actor_user_id: Mapped[int | None] = mapped_column(mysql.BIGINT(unsigned=True), nullable=True)
    customer_confirmation_ref: Mapped[str | None] = mapped_column(sa.String(100), nullable=True)
    notes: Mapped[str | None] = mapped_column(sa.Text(), nullable=True)


class PickupDispatch(Base):
    """Collection dispatch."""

    __tablename__ = "pickup_dispatches"
    __table_args__ = (
        sa.UniqueConstraint('dispatch_ref', name='uq_pickup_dispatches_dispatch_ref'),
        sa.ForeignKeyConstraint(['pickup_request_id'], ["pickup_requests.id"], name='fk_pickup_dispatches_pickup_request_id'),
        sa.ForeignKeyConstraint(['assigned_user_id'], ["users.id"], name='fk_pickup_dispatches_assigned_user_id'),
        sa.ForeignKeyConstraint(['created_by'], ["users.id"], name='fk_pickup_dispatches_created_by'),
        sa.Index('ix_pickup_dispatches_assigned_user_id_scheduled_start', 'assigned_user_id', 'scheduled_start'),
        sa.Index('ix_pickup_dispatches_pickup_request_id', 'pickup_request_id'),
        sa.Index('ix_pickup_dispatches_created_by', 'created_by'),
        {'mysql_engine': 'InnoDB', 'mysql_charset': 'utf8mb4', 'mysql_collate': 'utf8mb4_0900_ai_ci'},
    )

    id: Mapped[int] = mapped_column(mysql.BIGINT(unsigned=True), primary_key=True, autoincrement=True, nullable=False)
    dispatch_ref: Mapped[str] = mapped_column(sa.String(40), nullable=False)
    pickup_request_id: Mapped[int] = mapped_column(mysql.BIGINT(unsigned=True), nullable=False)
    assigned_user_id: Mapped[int | None] = mapped_column(mysql.BIGINT(unsigned=True), nullable=True)
    scheduled_start: Mapped[datetime | None] = mapped_column(mysql.DATETIME(fsp=6), nullable=True)
    scheduled_end: Mapped[datetime | None] = mapped_column(mysql.DATETIME(fsp=6), nullable=True)
    dispatch_status: Mapped[str] = mapped_column(sa.String(30), nullable=False)
    dispatched_at: Mapped[datetime | None] = mapped_column(mysql.DATETIME(fsp=6), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(mysql.DATETIME(fsp=6), nullable=True)
    failure_reason: Mapped[str | None] = mapped_column(sa.String(500), nullable=True)
    created_by: Mapped[int] = mapped_column(mysql.BIGINT(unsigned=True), nullable=False)
