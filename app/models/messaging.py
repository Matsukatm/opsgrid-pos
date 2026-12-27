"""ORM models: messaging domain."""
from __future__ import annotations

from datetime import date, datetime, time
from decimal import Decimal
from typing import Any

import sqlalchemy as sa
from sqlalchemy.dialects import mysql
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.schema import FetchedValue

from app.db.base import Base


class NotificationTemplate(Base):
    """Message templates."""

    __tablename__ = "notification_templates"
    __table_args__ = (
        sa.UniqueConstraint('template_code', 'channel_code', 'language_code', name='uq_notification_templates_template_code_channel_code_la_ac29e5ee'),
        {'mysql_engine': 'InnoDB', 'mysql_charset': 'utf8mb4', 'mysql_collate': 'utf8mb4_0900_ai_ci'},
    )

    id: Mapped[int] = mapped_column(mysql.BIGINT(unsigned=True), primary_key=True, autoincrement=True, nullable=False)
    template_code: Mapped[str] = mapped_column(sa.String(80), nullable=False)
    channel_code: Mapped[str] = mapped_column(sa.String(20), nullable=False)
    language_code: Mapped[str] = mapped_column(sa.String(10), nullable=False)
    subject: Mapped[str | None] = mapped_column(sa.String(200), nullable=True)
    body_template: Mapped[str] = mapped_column(sa.Text(), nullable=False)
    is_active: Mapped[bool] = mapped_column(sa.Boolean(), nullable=False, server_default=sa.text('1'))
    updated_at: Mapped[datetime] = mapped_column(mysql.DATETIME(fsp=6), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6)"), server_onupdate=FetchedValue())


class NotificationOutbox(Base):
    """Transactional outbox."""

    __tablename__ = "notification_outbox"
    __table_args__ = (
        sa.UniqueConstraint('event_key', name='uq_notification_outbox_event_key'),
        sa.ForeignKeyConstraint(['customer_id'], ["customers.id"], name='fk_notification_outbox_customer_id'),
        sa.Index('ix_notification_outbox_status_available_at', 'status', 'available_at'),
        sa.Index('ix_notification_outbox_customer_id', 'customer_id'),
        {'mysql_engine': 'InnoDB', 'mysql_charset': 'utf8mb4', 'mysql_collate': 'utf8mb4_0900_ai_ci'},
    )

    id: Mapped[int] = mapped_column(mysql.BIGINT(unsigned=True), primary_key=True, autoincrement=True, nullable=False)
    event_key: Mapped[str] = mapped_column(sa.String(150), nullable=False)
    customer_id: Mapped[int | None] = mapped_column(mysql.BIGINT(unsigned=True), nullable=True)
    channel_code: Mapped[str] = mapped_column(sa.String(20), nullable=False)
    recipient: Mapped[str] = mapped_column(sa.String(254), nullable=False)
    template_code: Mapped[str] = mapped_column(sa.String(80), nullable=False)
    payload_json: Mapped[Any] = mapped_column(sa.JSON(), nullable=False)
    status: Mapped[str] = mapped_column(sa.String(20), nullable=False, server_default=sa.text("'PENDING'"))
    available_at: Mapped[datetime] = mapped_column(mysql.DATETIME(fsp=6), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP(6)"))
    created_at: Mapped[datetime] = mapped_column(mysql.DATETIME(fsp=6), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP(6)"))


class NotificationAttempt(Base):
    """Provider attempts."""

    __tablename__ = "notification_attempts"
    __table_args__ = (
        sa.UniqueConstraint('outbox_id', 'attempt_no', name='uq_notification_attempts_outbox_id_attempt_no'),
        sa.ForeignKeyConstraint(['outbox_id'], ["notification_outbox.id"], name='fk_notification_attempts_outbox_id'),
        {'mysql_engine': 'InnoDB', 'mysql_charset': 'utf8mb4', 'mysql_collate': 'utf8mb4_0900_ai_ci'},
    )

    id: Mapped[int] = mapped_column(mysql.BIGINT(unsigned=True), primary_key=True, autoincrement=True, nullable=False)
    outbox_id: Mapped[int] = mapped_column(mysql.BIGINT(unsigned=True), nullable=False)
    attempt_no: Mapped[int] = mapped_column(sa.Integer(), nullable=False)
    provider_name: Mapped[str] = mapped_column(sa.String(40), nullable=False)
    provider_message_id: Mapped[str | None] = mapped_column(sa.String(150), nullable=True)
    status: Mapped[str] = mapped_column(sa.String(20), nullable=False)
    error_code: Mapped[str | None] = mapped_column(sa.String(50), nullable=True)
    error_message: Mapped[str | None] = mapped_column(sa.String(500), nullable=True)
    attempted_at: Mapped[datetime] = mapped_column(mysql.DATETIME(fsp=6), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP(6)"))
    delivered_at: Mapped[datetime | None] = mapped_column(mysql.DATETIME(fsp=6), nullable=True)
