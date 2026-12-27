"""ORM models: catalogue domain."""
from __future__ import annotations

from datetime import date, datetime, time
from decimal import Decimal
from typing import Any

import sqlalchemy as sa
from sqlalchemy.dialects import mysql
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.schema import FetchedValue

from app.db.base import Base


class ServiceCategory(Base):
    """Service groups."""

    __tablename__ = "service_categories"
    __table_args__ = (
        sa.UniqueConstraint('category_code', name='uq_service_categories_category_code'),
        {'mysql_engine': 'InnoDB', 'mysql_charset': 'utf8mb4', 'mysql_collate': 'utf8mb4_0900_ai_ci'},
    )

    id: Mapped[int] = mapped_column(mysql.BIGINT(unsigned=True), primary_key=True, autoincrement=True, nullable=False)
    category_code: Mapped[str] = mapped_column(sa.String(50), nullable=False)
    name: Mapped[str] = mapped_column(sa.String(120), nullable=False)
    module_code: Mapped[str] = mapped_column(sa.String(50), nullable=False)
    is_active: Mapped[bool] = mapped_column(sa.Boolean(), nullable=False, server_default=sa.text('1'))


class Service(Base):
    """Service catalogue."""

    __tablename__ = "services"
    __table_args__ = (
        sa.UniqueConstraint('service_code', name='uq_services_service_code'),
        sa.ForeignKeyConstraint(['service_category_id'], ["service_categories.id"], name='fk_services_service_category_id'),
        sa.CheckConstraint('default_duration_minutes IS NULL OR default_duration_minutes > 0', name='ck_services_duration'),
        sa.Index('ix_services_service_category_id', 'service_category_id'),
        {'mysql_engine': 'InnoDB', 'mysql_charset': 'utf8mb4', 'mysql_collate': 'utf8mb4_0900_ai_ci'},
    )

    id: Mapped[int] = mapped_column(mysql.BIGINT(unsigned=True), primary_key=True, autoincrement=True, nullable=False)
    service_category_id: Mapped[int | None] = mapped_column(mysql.BIGINT(unsigned=True), nullable=True)
    service_code: Mapped[str] = mapped_column(sa.String(50), nullable=False)
    module_code: Mapped[str] = mapped_column(sa.String(50), nullable=False)
    name: Mapped[str] = mapped_column(sa.String(150), nullable=False)
    description: Mapped[str | None] = mapped_column(sa.Text(), nullable=True)
    pricing_model: Mapped[str] = mapped_column(sa.String(30), nullable=False)
    default_duration_minutes: Mapped[int | None] = mapped_column(sa.Integer(), nullable=True)
    is_active: Mapped[bool] = mapped_column(sa.Boolean(), nullable=False, server_default=sa.text('1'))


class ServicePrice(Base):
    """Effective-dated prices."""

    __tablename__ = "service_prices"
    __table_args__ = (
        sa.ForeignKeyConstraint(['service_id'], ["services.id"], name='fk_service_prices_service_id'),
        sa.CheckConstraint('amount IS NOT NULL OR rate_per_sqm IS NOT NULL', name='ck_service_prices_has_price'),
        sa.CheckConstraint('COALESCE(amount,0) >= 0 AND COALESCE(rate_per_sqm,0) >= 0', name='ck_service_prices_nonneg'),
        sa.CheckConstraint('effective_to IS NULL OR effective_to > effective_from', name='ck_service_prices_period'),
        sa.Index('ix_service_prices_service_id_effective_from', 'service_id', 'effective_from'),
        {'mysql_engine': 'InnoDB', 'mysql_charset': 'utf8mb4', 'mysql_collate': 'utf8mb4_0900_ai_ci'},
    )

    id: Mapped[int] = mapped_column(mysql.BIGINT(unsigned=True), primary_key=True, autoincrement=True, nullable=False)
    service_id: Mapped[int] = mapped_column(mysql.BIGINT(unsigned=True), nullable=False)
    amount: Mapped[Decimal | None] = mapped_column(sa.Numeric(12, 2), nullable=True)
    rate_per_sqm: Mapped[Decimal | None] = mapped_column(sa.Numeric(12, 2), nullable=True)
    currency_code: Mapped[str] = mapped_column(sa.CHAR(3), nullable=False)
    effective_from: Mapped[datetime] = mapped_column(mysql.DATETIME(fsp=6), nullable=False)
    effective_to: Mapped[datetime | None] = mapped_column(mysql.DATETIME(fsp=6), nullable=True)
    tax_rate: Mapped[Decimal | None] = mapped_column(sa.Numeric(7, 4), nullable=True)
    is_public: Mapped[bool] = mapped_column(sa.Boolean(), nullable=False, server_default=sa.text('0'))
    created_at: Mapped[datetime] = mapped_column(mysql.DATETIME(fsp=6), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP(6)"))
