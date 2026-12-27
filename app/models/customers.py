"""ORM models: customers domain."""
from __future__ import annotations

from datetime import date, datetime, time
from decimal import Decimal
from typing import Any

import sqlalchemy as sa
from sqlalchemy.dialects import mysql
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.schema import FetchedValue

from app.db.base import Base


class Customer(Base):
    """Customer profile shared by modules."""

    __tablename__ = "customers"
    __table_args__ = (
        sa.UniqueConstraint('customer_ref', name='uq_customers_customer_ref'),
        sa.Index('ix_customers_full_name', 'full_name'),
        {'mysql_engine': 'InnoDB', 'mysql_charset': 'utf8mb4', 'mysql_collate': 'utf8mb4_0900_ai_ci'},
    )

    id: Mapped[int] = mapped_column(mysql.BIGINT(unsigned=True), primary_key=True, autoincrement=True, nullable=False)
    customer_ref: Mapped[str] = mapped_column(sa.String(40), nullable=False)
    full_name: Mapped[str] = mapped_column(sa.String(150), nullable=False)
    email: Mapped[str | None] = mapped_column(sa.String(254), nullable=True)
    notes: Mapped[str | None] = mapped_column(sa.Text(), nullable=True)
    is_active: Mapped[bool] = mapped_column(sa.Boolean(), nullable=False, server_default=sa.text('1'))
    created_at: Mapped[datetime] = mapped_column(mysql.DATETIME(fsp=6), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP(6)"))
    updated_at: Mapped[datetime] = mapped_column(mysql.DATETIME(fsp=6), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6)"), server_onupdate=FetchedValue())
    phones: Mapped[list["CustomerPhone"]] = relationship(back_populates="customer", foreign_keys="CustomerPhone.customer_id", lazy="raise")
    addresses: Mapped[list["CustomerAddress"]] = relationship(back_populates="customer", foreign_keys="CustomerAddress.customer_id", lazy="raise")


class CustomerPhone(Base):
    """Customer phone numbers."""

    __tablename__ = "customer_phones"
    __table_args__ = (
        sa.UniqueConstraint('customer_id', 'phone_e164', name='uq_customer_phones_customer_id_phone_e164'),
        sa.UniqueConstraint('primary_key_guard', name='uq_customer_phones_primary_key_guard'),
        sa.ForeignKeyConstraint(['customer_id'], ["customers.id"], name='fk_customer_phones_customer_id'),
        sa.Index('ix_customer_phones_phone_e164', 'phone_e164'),
        {'mysql_engine': 'InnoDB', 'mysql_charset': 'utf8mb4', 'mysql_collate': 'utf8mb4_0900_ai_ci'},
    )

    id: Mapped[int] = mapped_column(mysql.BIGINT(unsigned=True), primary_key=True, autoincrement=True, nullable=False)
    customer_id: Mapped[int] = mapped_column(mysql.BIGINT(unsigned=True), nullable=False)
    phone_e164: Mapped[str] = mapped_column(sa.String(20), nullable=False)
    label: Mapped[str | None] = mapped_column(sa.String(40), nullable=True)
    is_primary: Mapped[bool] = mapped_column(sa.Boolean(), nullable=False, server_default=sa.text('0'))
    verified_at: Mapped[datetime | None] = mapped_column(mysql.DATETIME(fsp=6), nullable=True)
    primary_key_guard: Mapped[int | None] = mapped_column(mysql.BIGINT(unsigned=True), sa.Computed('CASE WHEN is_primary = 1 THEN customer_id END', persisted=True), nullable=True)
    customer: Mapped["Customer"] = relationship(back_populates="phones", foreign_keys=[customer_id], lazy="raise")


class CustomerAddress(Base):
    """Pickup and delivery addresses."""

    __tablename__ = "customer_addresses"
    __table_args__ = (
        sa.ForeignKeyConstraint(['customer_id'], ["customers.id"], name='fk_customer_addresses_customer_id'),
        sa.Index('ix_customer_addresses_customer_id', 'customer_id'),
        {'mysql_engine': 'InnoDB', 'mysql_charset': 'utf8mb4', 'mysql_collate': 'utf8mb4_0900_ai_ci'},
    )

    id: Mapped[int] = mapped_column(mysql.BIGINT(unsigned=True), primary_key=True, autoincrement=True, nullable=False)
    customer_id: Mapped[int] = mapped_column(mysql.BIGINT(unsigned=True), nullable=False)
    label: Mapped[str | None] = mapped_column(sa.String(40), nullable=True)
    address_text: Mapped[str] = mapped_column(sa.Text(), nullable=False)
    landmark: Mapped[str | None] = mapped_column(sa.String(255), nullable=True)
    latitude: Mapped[Decimal | None] = mapped_column(sa.Numeric(10, 7), nullable=True)
    longitude: Mapped[Decimal | None] = mapped_column(sa.Numeric(10, 7), nullable=True)
    is_default: Mapped[bool] = mapped_column(sa.Boolean(), nullable=False, server_default=sa.text('0'))
    created_at: Mapped[datetime] = mapped_column(mysql.DATETIME(fsp=6), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP(6)"))
    customer: Mapped["Customer"] = relationship(back_populates="addresses", foreign_keys=[customer_id], lazy="raise")


class CustomerContactPreference(Base):
    """Consent and opt-out."""

    __tablename__ = "customer_contact_preferences"
    __table_args__ = (
        sa.UniqueConstraint('customer_id', 'channel_code', name='uq_customer_contact_preferences_customer_id_channel_code'),
        sa.ForeignKeyConstraint(['customer_id'], ["customers.id"], name='fk_customer_contact_preferences_customer_id'),
        {'mysql_engine': 'InnoDB', 'mysql_charset': 'utf8mb4', 'mysql_collate': 'utf8mb4_0900_ai_ci'},
    )

    id: Mapped[int] = mapped_column(mysql.BIGINT(unsigned=True), primary_key=True, autoincrement=True, nullable=False)
    customer_id: Mapped[int] = mapped_column(mysql.BIGINT(unsigned=True), nullable=False)
    channel_code: Mapped[str] = mapped_column(sa.String(20), nullable=False)
    operational_allowed: Mapped[bool] = mapped_column(sa.Boolean(), nullable=False, server_default=sa.text('1'))
    marketing_allowed: Mapped[bool] = mapped_column(sa.Boolean(), nullable=False, server_default=sa.text('0'))
    updated_at: Mapped[datetime] = mapped_column(mysql.DATETIME(fsp=6), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6)"), server_onupdate=FetchedValue())


class PublicVerificationToken(Base):
    """Hashed short-lived verification tokens."""

    __tablename__ = "public_verification_tokens"
    __table_args__ = (
        sa.CheckConstraint('attempt_count >= 0', name='ck_public_verification_tokens_attempts'),
        sa.Index('ix_public_verification_tokens_phone_e164_purpose_expires_at', 'phone_e164', 'purpose', 'expires_at'),
        {'mysql_engine': 'InnoDB', 'mysql_charset': 'utf8mb4', 'mysql_collate': 'utf8mb4_0900_ai_ci'},
    )

    id: Mapped[int] = mapped_column(mysql.BIGINT(unsigned=True), primary_key=True, autoincrement=True, nullable=False)
    subject_type: Mapped[str] = mapped_column(sa.String(40), nullable=False)
    subject_id: Mapped[int] = mapped_column(mysql.BIGINT(unsigned=True), nullable=False)
    phone_e164: Mapped[str] = mapped_column(sa.String(20), nullable=False)
    token_hash: Mapped[str] = mapped_column(sa.CHAR(64), nullable=False)
    purpose: Mapped[str] = mapped_column(sa.String(40), nullable=False)
    expires_at: Mapped[datetime] = mapped_column(mysql.DATETIME(fsp=6), nullable=False)
    consumed_at: Mapped[datetime | None] = mapped_column(mysql.DATETIME(fsp=6), nullable=True)
    attempt_count: Mapped[int] = mapped_column(sa.Integer(), nullable=False, server_default=sa.text('0'))
    created_at: Mapped[datetime] = mapped_column(mysql.DATETIME(fsp=6), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP(6)"))
