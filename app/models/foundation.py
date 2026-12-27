"""ORM models: foundation domain."""
from __future__ import annotations

from datetime import date, datetime, time
from decimal import Decimal
from typing import Any

import sqlalchemy as sa
from sqlalchemy.dialects import mysql
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.schema import FetchedValue

from app.db.base import Base


class User(Base):
    """Staff and administrator accounts."""

    __tablename__ = "users"
    __table_args__ = (
        sa.UniqueConstraint('username', name='uq_users_username'),
        sa.UniqueConstraint('email', name='uq_users_email'),
        {'mysql_engine': 'InnoDB', 'mysql_charset': 'utf8mb4', 'mysql_collate': 'utf8mb4_0900_ai_ci'},
    )

    id: Mapped[int] = mapped_column(mysql.BIGINT(unsigned=True), primary_key=True, autoincrement=True, nullable=False)
    full_name: Mapped[str] = mapped_column(sa.String(150), nullable=False)
    username: Mapped[str] = mapped_column(sa.String(80), nullable=False)
    email: Mapped[str | None] = mapped_column(sa.String(254), nullable=True)
    phone: Mapped[str | None] = mapped_column(sa.String(20), nullable=True)
    password_hash: Mapped[str] = mapped_column(sa.String(255), nullable=False)
    is_active: Mapped[bool] = mapped_column(sa.Boolean(), nullable=False, server_default=sa.text('1'))
    must_change_password: Mapped[bool] = mapped_column(sa.Boolean(), nullable=False, server_default=sa.text('1'))
    last_login_at: Mapped[datetime | None] = mapped_column(mysql.DATETIME(fsp=6), nullable=True)
    created_at: Mapped[datetime] = mapped_column(mysql.DATETIME(fsp=6), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP(6)"))
    updated_at: Mapped[datetime] = mapped_column(mysql.DATETIME(fsp=6), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6)"), server_onupdate=FetchedValue())


class Role(Base):
    """Named roles."""

    __tablename__ = "roles"
    __table_args__ = (
        sa.UniqueConstraint('role_code', name='uq_roles_role_code'),
        {'mysql_engine': 'InnoDB', 'mysql_charset': 'utf8mb4', 'mysql_collate': 'utf8mb4_0900_ai_ci'},
    )

    id: Mapped[int] = mapped_column(mysql.BIGINT(unsigned=True), primary_key=True, autoincrement=True, nullable=False)
    role_code: Mapped[str] = mapped_column(sa.String(50), nullable=False)
    role_name: Mapped[str] = mapped_column(sa.String(100), nullable=False)
    description: Mapped[str | None] = mapped_column(sa.String(255), nullable=True)
    is_system_role: Mapped[bool] = mapped_column(sa.Boolean(), nullable=False, server_default=sa.text('0'))
    created_at: Mapped[datetime] = mapped_column(mysql.DATETIME(fsp=6), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP(6)"))


class Permission(Base):
    """Atomic permissions."""

    __tablename__ = "permissions"
    __table_args__ = (
        sa.UniqueConstraint('permission_code', name='uq_permissions_permission_code'),
        {'mysql_engine': 'InnoDB', 'mysql_charset': 'utf8mb4', 'mysql_collate': 'utf8mb4_0900_ai_ci'},
    )

    id: Mapped[int] = mapped_column(mysql.BIGINT(unsigned=True), primary_key=True, autoincrement=True, nullable=False)
    permission_code: Mapped[str] = mapped_column(sa.String(80), nullable=False)
    description: Mapped[str] = mapped_column(sa.String(255), nullable=False)


class UserRole(Base):
    """Role assignments."""

    __tablename__ = "user_roles"
    __table_args__ = (
        sa.ForeignKeyConstraint(['user_id'], ["users.id"], name='fk_user_roles_user_id'),
        sa.ForeignKeyConstraint(['role_id'], ["roles.id"], name='fk_user_roles_role_id'),
        sa.ForeignKeyConstraint(['assigned_by'], ["users.id"], name='fk_user_roles_assigned_by'),
        sa.Index('ix_user_roles_role_id', 'role_id'),
        sa.Index('ix_user_roles_assigned_by', 'assigned_by'),
        {'mysql_engine': 'InnoDB', 'mysql_charset': 'utf8mb4', 'mysql_collate': 'utf8mb4_0900_ai_ci'},
    )

    user_id: Mapped[int] = mapped_column(mysql.BIGINT(unsigned=True), primary_key=True, autoincrement=False, nullable=False)
    role_id: Mapped[int] = mapped_column(mysql.BIGINT(unsigned=True), primary_key=True, autoincrement=False, nullable=False)
    assigned_by: Mapped[int] = mapped_column(mysql.BIGINT(unsigned=True), nullable=False)
    assigned_at: Mapped[datetime] = mapped_column(mysql.DATETIME(fsp=6), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP(6)"))


class RolePermission(Base):
    """Permissions granted to roles."""

    __tablename__ = "role_permissions"
    __table_args__ = (
        sa.ForeignKeyConstraint(['role_id'], ["roles.id"], name='fk_role_permissions_role_id'),
        sa.ForeignKeyConstraint(['permission_id'], ["permissions.id"], name='fk_role_permissions_permission_id'),
        sa.Index('ix_role_permissions_permission_id', 'permission_id'),
        {'mysql_engine': 'InnoDB', 'mysql_charset': 'utf8mb4', 'mysql_collate': 'utf8mb4_0900_ai_ci'},
    )

    role_id: Mapped[int] = mapped_column(mysql.BIGINT(unsigned=True), primary_key=True, autoincrement=False, nullable=False)
    permission_id: Mapped[int] = mapped_column(mysql.BIGINT(unsigned=True), primary_key=True, autoincrement=False, nullable=False)


class RefreshSession(Base):
    """Revocable refresh sessions."""

    __tablename__ = "refresh_sessions"
    __table_args__ = (
        sa.UniqueConstraint('token_hash', name='uq_refresh_sessions_token_hash'),
        sa.ForeignKeyConstraint(['user_id'], ["users.id"], name='fk_refresh_sessions_user_id'),
        sa.Index('ix_refresh_sessions_user_id', 'user_id'),
        {'mysql_engine': 'InnoDB', 'mysql_charset': 'utf8mb4', 'mysql_collate': 'utf8mb4_0900_ai_ci'},
    )

    id: Mapped[int] = mapped_column(mysql.BIGINT(unsigned=True), primary_key=True, autoincrement=True, nullable=False)
    user_id: Mapped[int] = mapped_column(mysql.BIGINT(unsigned=True), nullable=False)
    token_hash: Mapped[str] = mapped_column(sa.CHAR(64), nullable=False)
    expires_at: Mapped[datetime] = mapped_column(mysql.DATETIME(fsp=6), nullable=False)
    revoked_at: Mapped[datetime | None] = mapped_column(mysql.DATETIME(fsp=6), nullable=True)
    device_label: Mapped[str | None] = mapped_column(sa.String(100), nullable=True)
    ip_address: Mapped[str | None] = mapped_column(sa.String(45), nullable=True)
    created_at: Mapped[datetime] = mapped_column(mysql.DATETIME(fsp=6), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP(6)"))


class FileAsset(Base):
    """Private object-storage metadata (no file bytes)."""

    __tablename__ = "file_assets"
    __table_args__ = (
        sa.UniqueConstraint('object_key', name='uq_file_assets_object_key'),
        sa.ForeignKeyConstraint(['uploaded_by'], ["users.id"], name='fk_file_assets_uploaded_by'),
        sa.CheckConstraint('size_bytes >= 0', name='ck_file_assets_size'),
        sa.Index('ix_file_assets_uploaded_by', 'uploaded_by'),
        {'mysql_engine': 'InnoDB', 'mysql_charset': 'utf8mb4', 'mysql_collate': 'utf8mb4_0900_ai_ci'},
    )

    id: Mapped[int] = mapped_column(mysql.BIGINT(unsigned=True), primary_key=True, autoincrement=True, nullable=False)
    storage_provider: Mapped[str] = mapped_column(sa.String(40), nullable=False)
    bucket_name: Mapped[str] = mapped_column(sa.String(100), nullable=False)
    object_key: Mapped[str] = mapped_column(sa.String(512), nullable=False)
    original_filename: Mapped[str] = mapped_column(sa.String(255), nullable=False)
    mime_type: Mapped[str] = mapped_column(sa.String(100), nullable=False)
    size_bytes: Mapped[int] = mapped_column(mysql.BIGINT(unsigned=True), nullable=False)
    checksum_sha256: Mapped[str] = mapped_column(sa.CHAR(64), nullable=False)
    uploaded_by: Mapped[int] = mapped_column(mysql.BIGINT(unsigned=True), nullable=False)
    uploaded_at: Mapped[datetime] = mapped_column(mysql.DATETIME(fsp=6), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP(6)"))
    retention_state: Mapped[str] = mapped_column(sa.String(30), nullable=False, server_default=sa.text("'ACTIVE'"))


class BusinessProfile(Base):
    """Single row describing the installed business."""

    __tablename__ = "business_profile"
    __table_args__ = (
        sa.UniqueConstraint('singleton_key', name='uq_business_profile_singleton_key'),
        sa.ForeignKeyConstraint(['logo_asset_id'], ["file_assets.id"], name='fk_business_profile_logo_asset_id'),
        sa.CheckConstraint('singleton_key = 1', name='ck_business_profile_singleton'),
        sa.Index('ix_business_profile_logo_asset_id', 'logo_asset_id'),
        {'mysql_engine': 'InnoDB', 'mysql_charset': 'utf8mb4', 'mysql_collate': 'utf8mb4_0900_ai_ci'},
    )

    id: Mapped[int] = mapped_column(mysql.BIGINT(unsigned=True), primary_key=True, autoincrement=True, nullable=False)
    singleton_key: Mapped[int] = mapped_column(sa.Integer(), nullable=False, server_default=sa.text('1'))
    business_name: Mapped[str] = mapped_column(sa.String(150), nullable=False)
    legal_name: Mapped[str | None] = mapped_column(sa.String(200), nullable=True)
    phone: Mapped[str] = mapped_column(sa.String(20), nullable=False)
    email: Mapped[str | None] = mapped_column(sa.String(254), nullable=True)
    address_text: Mapped[str | None] = mapped_column(sa.Text(), nullable=True)
    logo_asset_id: Mapped[int | None] = mapped_column(mysql.BIGINT(unsigned=True), nullable=True)
    currency_code: Mapped[str] = mapped_column(sa.CHAR(3), nullable=False, server_default=sa.text("'KES'"))
    timezone: Mapped[str] = mapped_column(sa.String(64), nullable=False, server_default=sa.text("'Africa/Nairobi'"))
    tax_registration_no: Mapped[str | None] = mapped_column(sa.String(50), nullable=True)
    receipt_footer: Mapped[str | None] = mapped_column(sa.Text(), nullable=True)
    created_at: Mapped[datetime] = mapped_column(mysql.DATETIME(fsp=6), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP(6)"))
    updated_at: Mapped[datetime] = mapped_column(mysql.DATETIME(fsp=6), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6)"), server_onupdate=FetchedValue())


class ModuleEntitlement(Base):
    """Enabled modules and features. feature_code '' means the module itself."""

    __tablename__ = "module_entitlements"
    __table_args__ = (
        sa.UniqueConstraint('module_code', 'feature_code', name='uq_module_entitlements_module_code_feature_code'),
        {'mysql_engine': 'InnoDB', 'mysql_charset': 'utf8mb4', 'mysql_collate': 'utf8mb4_0900_ai_ci'},
    )

    id: Mapped[int] = mapped_column(mysql.BIGINT(unsigned=True), primary_key=True, autoincrement=True, nullable=False)
    module_code: Mapped[str] = mapped_column(sa.String(50), nullable=False)
    feature_code: Mapped[str] = mapped_column(sa.String(80), nullable=False, server_default=sa.text("''"))
    is_enabled: Mapped[bool] = mapped_column(sa.Boolean(), nullable=False, server_default=sa.text('0'))
    package_code: Mapped[str | None] = mapped_column(sa.String(50), nullable=True)
    activated_at: Mapped[datetime | None] = mapped_column(mysql.DATETIME(fsp=6), nullable=True)
    expires_at: Mapped[datetime | None] = mapped_column(mysql.DATETIME(fsp=6), nullable=True)
    settings_json: Mapped[Any | None] = mapped_column(sa.JSON(), nullable=True)


class BusinessSetting(Base):
    """Typed settings. JSON null means not yet decided."""

    __tablename__ = "business_settings"
    __table_args__ = (
        sa.UniqueConstraint('setting_key', name='uq_business_settings_setting_key'),
        sa.ForeignKeyConstraint(['updated_by'], ["users.id"], name='fk_business_settings_updated_by'),
        sa.Index('ix_business_settings_updated_by', 'updated_by'),
        {'mysql_engine': 'InnoDB', 'mysql_charset': 'utf8mb4', 'mysql_collate': 'utf8mb4_0900_ai_ci'},
    )

    id: Mapped[int] = mapped_column(mysql.BIGINT(unsigned=True), primary_key=True, autoincrement=True, nullable=False)
    setting_key: Mapped[str] = mapped_column(sa.String(120), nullable=False)
    setting_value: Mapped[Any] = mapped_column(sa.JSON(), nullable=False)
    value_type: Mapped[str] = mapped_column(sa.String(20), nullable=False)
    is_public: Mapped[bool] = mapped_column(sa.Boolean(), nullable=False, server_default=sa.text('0'))
    updated_by: Mapped[int | None] = mapped_column(mysql.BIGINT(unsigned=True), nullable=True)
    updated_at: Mapped[datetime] = mapped_column(mysql.DATETIME(fsp=6), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6)"), server_onupdate=FetchedValue())


class DocumentSequence(Base):
    """Gap-controlled document counters (replaces receipt_sequences)."""

    __tablename__ = "document_sequences"
    __table_args__ = (
        sa.UniqueConstraint('document_type', 'period_key', name='uq_document_sequences_document_type_period_key'),
        sa.CheckConstraint('current_value >= 0', name='ck_document_sequences_value'),
        {'mysql_engine': 'InnoDB', 'mysql_charset': 'utf8mb4', 'mysql_collate': 'utf8mb4_0900_ai_ci'},
    )

    id: Mapped[int] = mapped_column(mysql.BIGINT(unsigned=True), primary_key=True, autoincrement=True, nullable=False)
    document_type: Mapped[str] = mapped_column(sa.String(40), nullable=False)
    period_key: Mapped[str] = mapped_column(sa.String(16), nullable=False, server_default=sa.text("'NEVER'"))
    prefix: Mapped[str] = mapped_column(sa.String(16), nullable=False)
    current_value: Mapped[int] = mapped_column(mysql.BIGINT(unsigned=True), nullable=False, server_default=sa.text('0'))


class AuditEvent(Base):
    """Append-only record of sensitive actions."""

    __tablename__ = "audit_events"
    __table_args__ = (
        sa.ForeignKeyConstraint(['actor_user_id'], ["users.id"], name='fk_audit_events_actor_user_id'),
        sa.Index('ix_audit_events_entity_type_entity_id_occurred_at', 'entity_type', 'entity_id', 'occurred_at'),
        sa.Index('ix_audit_events_actor_user_id', 'actor_user_id'),
        {'mysql_engine': 'InnoDB', 'mysql_charset': 'utf8mb4', 'mysql_collate': 'utf8mb4_0900_ai_ci'},
    )

    id: Mapped[int] = mapped_column(mysql.BIGINT(unsigned=True), primary_key=True, autoincrement=True, nullable=False)
    actor_user_id: Mapped[int | None] = mapped_column(mysql.BIGINT(unsigned=True), nullable=True)
    action_code: Mapped[str] = mapped_column(sa.String(80), nullable=False)
    entity_type: Mapped[str] = mapped_column(sa.String(80), nullable=False)
    entity_id: Mapped[int] = mapped_column(mysql.BIGINT(unsigned=True), nullable=False)
    before_json: Mapped[Any | None] = mapped_column(sa.JSON(), nullable=True)
    after_json: Mapped[Any | None] = mapped_column(sa.JSON(), nullable=True)
    reason: Mapped[str | None] = mapped_column(sa.String(500), nullable=True)
    request_id: Mapped[str | None] = mapped_column(sa.String(64), nullable=True)
    ip_address: Mapped[str | None] = mapped_column(sa.String(45), nullable=True)
    occurred_at: Mapped[datetime] = mapped_column(mysql.DATETIME(fsp=6), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP(6)"))
