"""Create foundation tables

Revision ID: 0001
Revises: 
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import mysql

revision = '0001'
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        'users',
        sa.Column('id', mysql.BIGINT(unsigned=True), primary_key=True, autoincrement=True, nullable=False),
        sa.Column('full_name', sa.String(150), nullable=False),
        sa.Column('username', sa.String(80), nullable=False),
        sa.Column('email', sa.String(254), nullable=True),
        sa.Column('phone', sa.String(20), nullable=True),
        sa.Column('password_hash', sa.String(255), nullable=False),
        sa.Column('is_active', sa.Boolean(), nullable=False, server_default=sa.text('1')),
        sa.Column('must_change_password', sa.Boolean(), nullable=False, server_default=sa.text('1')),
        sa.Column('last_login_at', mysql.DATETIME(fsp=6), nullable=True),
        sa.Column('created_at', mysql.DATETIME(fsp=6), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP(6)")),
        sa.Column('updated_at', mysql.DATETIME(fsp=6), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6)")),
        sa.UniqueConstraint('username', name='uq_users_username'),
        sa.UniqueConstraint('email', name='uq_users_email'),
        mysql_engine='InnoDB',
        mysql_charset='utf8mb4',
        mysql_collate='utf8mb4_0900_ai_ci',
    )
    op.create_table(
        'roles',
        sa.Column('id', mysql.BIGINT(unsigned=True), primary_key=True, autoincrement=True, nullable=False),
        sa.Column('role_code', sa.String(50), nullable=False),
        sa.Column('role_name', sa.String(100), nullable=False),
        sa.Column('description', sa.String(255), nullable=True),
        sa.Column('is_system_role', sa.Boolean(), nullable=False, server_default=sa.text('0')),
        sa.Column('created_at', mysql.DATETIME(fsp=6), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP(6)")),
        sa.UniqueConstraint('role_code', name='uq_roles_role_code'),
        mysql_engine='InnoDB',
        mysql_charset='utf8mb4',
        mysql_collate='utf8mb4_0900_ai_ci',
    )
    op.create_table(
        'permissions',
        sa.Column('id', mysql.BIGINT(unsigned=True), primary_key=True, autoincrement=True, nullable=False),
        sa.Column('permission_code', sa.String(80), nullable=False),
        sa.Column('description', sa.String(255), nullable=False),
        sa.UniqueConstraint('permission_code', name='uq_permissions_permission_code'),
        mysql_engine='InnoDB',
        mysql_charset='utf8mb4',
        mysql_collate='utf8mb4_0900_ai_ci',
    )
    op.create_table(
        'user_roles',
        sa.Column('user_id', mysql.BIGINT(unsigned=True), primary_key=True, autoincrement=False, nullable=False),
        sa.Column('role_id', mysql.BIGINT(unsigned=True), primary_key=True, autoincrement=False, nullable=False),
        sa.Column('assigned_by', mysql.BIGINT(unsigned=True), nullable=False),
        sa.Column('assigned_at', mysql.DATETIME(fsp=6), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP(6)")),
        sa.ForeignKeyConstraint(['user_id'], ["users.id"], name='fk_user_roles_user_id'),
        sa.ForeignKeyConstraint(['role_id'], ["roles.id"], name='fk_user_roles_role_id'),
        sa.ForeignKeyConstraint(['assigned_by'], ["users.id"], name='fk_user_roles_assigned_by'),
        mysql_engine='InnoDB',
        mysql_charset='utf8mb4',
        mysql_collate='utf8mb4_0900_ai_ci',
    )
    op.create_index('ix_user_roles_role_id', 'user_roles', ['role_id'])
    op.create_index('ix_user_roles_assigned_by', 'user_roles', ['assigned_by'])
    op.create_table(
        'role_permissions',
        sa.Column('role_id', mysql.BIGINT(unsigned=True), primary_key=True, autoincrement=False, nullable=False),
        sa.Column('permission_id', mysql.BIGINT(unsigned=True), primary_key=True, autoincrement=False, nullable=False),
        sa.ForeignKeyConstraint(['role_id'], ["roles.id"], name='fk_role_permissions_role_id'),
        sa.ForeignKeyConstraint(['permission_id'], ["permissions.id"], name='fk_role_permissions_permission_id'),
        mysql_engine='InnoDB',
        mysql_charset='utf8mb4',
        mysql_collate='utf8mb4_0900_ai_ci',
    )
    op.create_index('ix_role_permissions_permission_id', 'role_permissions', ['permission_id'])
    op.create_table(
        'refresh_sessions',
        sa.Column('id', mysql.BIGINT(unsigned=True), primary_key=True, autoincrement=True, nullable=False),
        sa.Column('user_id', mysql.BIGINT(unsigned=True), nullable=False),
        sa.Column('token_hash', sa.CHAR(64), nullable=False),
        sa.Column('expires_at', mysql.DATETIME(fsp=6), nullable=False),
        sa.Column('revoked_at', mysql.DATETIME(fsp=6), nullable=True),
        sa.Column('device_label', sa.String(100), nullable=True),
        sa.Column('ip_address', sa.String(45), nullable=True),
        sa.Column('created_at', mysql.DATETIME(fsp=6), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP(6)")),
        sa.UniqueConstraint('token_hash', name='uq_refresh_sessions_token_hash'),
        sa.ForeignKeyConstraint(['user_id'], ["users.id"], name='fk_refresh_sessions_user_id'),
        mysql_engine='InnoDB',
        mysql_charset='utf8mb4',
        mysql_collate='utf8mb4_0900_ai_ci',
    )
    op.create_index('ix_refresh_sessions_user_id', 'refresh_sessions', ['user_id'])
    op.create_table(
        'file_assets',
        sa.Column('id', mysql.BIGINT(unsigned=True), primary_key=True, autoincrement=True, nullable=False),
        sa.Column('storage_provider', sa.String(40), nullable=False),
        sa.Column('bucket_name', sa.String(100), nullable=False),
        sa.Column('object_key', sa.String(512), nullable=False),
        sa.Column('original_filename', sa.String(255), nullable=False),
        sa.Column('mime_type', sa.String(100), nullable=False),
        sa.Column('size_bytes', mysql.BIGINT(unsigned=True), nullable=False),
        sa.Column('checksum_sha256', sa.CHAR(64), nullable=False),
        sa.Column('uploaded_by', mysql.BIGINT(unsigned=True), nullable=False),
        sa.Column('uploaded_at', mysql.DATETIME(fsp=6), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP(6)")),
        sa.Column('retention_state', sa.String(30), nullable=False, server_default=sa.text("'ACTIVE'")),
        sa.UniqueConstraint('object_key', name='uq_file_assets_object_key'),
        sa.ForeignKeyConstraint(['uploaded_by'], ["users.id"], name='fk_file_assets_uploaded_by'),
        sa.CheckConstraint('size_bytes >= 0', name='ck_file_assets_size'),
        mysql_engine='InnoDB',
        mysql_charset='utf8mb4',
        mysql_collate='utf8mb4_0900_ai_ci',
    )
    op.create_index('ix_file_assets_uploaded_by', 'file_assets', ['uploaded_by'])
    op.create_table(
        'business_profile',
        sa.Column('id', mysql.BIGINT(unsigned=True), primary_key=True, autoincrement=True, nullable=False),
        sa.Column('singleton_key', sa.Integer(), nullable=False, server_default=sa.text('1')),
        sa.Column('business_name', sa.String(150), nullable=False),
        sa.Column('legal_name', sa.String(200), nullable=True),
        sa.Column('phone', sa.String(20), nullable=False),
        sa.Column('email', sa.String(254), nullable=True),
        sa.Column('address_text', sa.Text(), nullable=True),
        sa.Column('logo_asset_id', mysql.BIGINT(unsigned=True), nullable=True),
        sa.Column('currency_code', sa.CHAR(3), nullable=False, server_default=sa.text("'KES'")),
        sa.Column('timezone', sa.String(64), nullable=False, server_default=sa.text("'Africa/Nairobi'")),
        sa.Column('tax_registration_no', sa.String(50), nullable=True),
        sa.Column('receipt_footer', sa.Text(), nullable=True),
        sa.Column('created_at', mysql.DATETIME(fsp=6), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP(6)")),
        sa.Column('updated_at', mysql.DATETIME(fsp=6), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6)")),
        sa.UniqueConstraint('singleton_key', name='uq_business_profile_singleton_key'),
        sa.ForeignKeyConstraint(['logo_asset_id'], ["file_assets.id"], name='fk_business_profile_logo_asset_id'),
        sa.CheckConstraint('singleton_key = 1', name='ck_business_profile_singleton'),
        mysql_engine='InnoDB',
        mysql_charset='utf8mb4',
        mysql_collate='utf8mb4_0900_ai_ci',
    )
    op.create_index('ix_business_profile_logo_asset_id', 'business_profile', ['logo_asset_id'])
    op.create_table(
        'module_entitlements',
        sa.Column('id', mysql.BIGINT(unsigned=True), primary_key=True, autoincrement=True, nullable=False),
        sa.Column('module_code', sa.String(50), nullable=False),
        sa.Column('feature_code', sa.String(80), nullable=False, server_default=sa.text("''")),
        sa.Column('is_enabled', sa.Boolean(), nullable=False, server_default=sa.text('0')),
        sa.Column('package_code', sa.String(50), nullable=True),
        sa.Column('activated_at', mysql.DATETIME(fsp=6), nullable=True),
        sa.Column('expires_at', mysql.DATETIME(fsp=6), nullable=True),
        sa.Column('settings_json', sa.JSON(), nullable=True),
        sa.UniqueConstraint('module_code', 'feature_code', name='uq_module_entitlements_module_code_feature_code'),
        mysql_engine='InnoDB',
        mysql_charset='utf8mb4',
        mysql_collate='utf8mb4_0900_ai_ci',
    )
    op.create_table(
        'business_settings',
        sa.Column('id', mysql.BIGINT(unsigned=True), primary_key=True, autoincrement=True, nullable=False),
        sa.Column('setting_key', sa.String(120), nullable=False),
        sa.Column('setting_value', sa.JSON(), nullable=False),
        sa.Column('value_type', sa.String(20), nullable=False),
        sa.Column('is_public', sa.Boolean(), nullable=False, server_default=sa.text('0')),
        sa.Column('updated_by', mysql.BIGINT(unsigned=True), nullable=True),
        sa.Column('updated_at', mysql.DATETIME(fsp=6), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6)")),
        sa.UniqueConstraint('setting_key', name='uq_business_settings_setting_key'),
        sa.ForeignKeyConstraint(['updated_by'], ["users.id"], name='fk_business_settings_updated_by'),
        mysql_engine='InnoDB',
        mysql_charset='utf8mb4',
        mysql_collate='utf8mb4_0900_ai_ci',
    )
    op.create_index('ix_business_settings_updated_by', 'business_settings', ['updated_by'])
    op.create_table(
        'document_sequences',
        sa.Column('id', mysql.BIGINT(unsigned=True), primary_key=True, autoincrement=True, nullable=False),
        sa.Column('document_type', sa.String(40), nullable=False),
        sa.Column('period_key', sa.String(16), nullable=False, server_default=sa.text("'NEVER'")),
        sa.Column('prefix', sa.String(16), nullable=False),
        sa.Column('current_value', mysql.BIGINT(unsigned=True), nullable=False, server_default=sa.text('0')),
        sa.UniqueConstraint('document_type', 'period_key', name='uq_document_sequences_document_type_period_key'),
        sa.CheckConstraint('current_value >= 0', name='ck_document_sequences_value'),
        mysql_engine='InnoDB',
        mysql_charset='utf8mb4',
        mysql_collate='utf8mb4_0900_ai_ci',
    )
    op.create_table(
        'audit_events',
        sa.Column('id', mysql.BIGINT(unsigned=True), primary_key=True, autoincrement=True, nullable=False),
        sa.Column('actor_user_id', mysql.BIGINT(unsigned=True), nullable=True),
        sa.Column('action_code', sa.String(80), nullable=False),
        sa.Column('entity_type', sa.String(80), nullable=False),
        sa.Column('entity_id', mysql.BIGINT(unsigned=True), nullable=False),
        sa.Column('before_json', sa.JSON(), nullable=True),
        sa.Column('after_json', sa.JSON(), nullable=True),
        sa.Column('reason', sa.String(500), nullable=True),
        sa.Column('request_id', sa.String(64), nullable=True),
        sa.Column('ip_address', sa.String(45), nullable=True),
        sa.Column('occurred_at', mysql.DATETIME(fsp=6), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP(6)")),
        sa.ForeignKeyConstraint(['actor_user_id'], ["users.id"], name='fk_audit_events_actor_user_id'),
        mysql_engine='InnoDB',
        mysql_charset='utf8mb4',
        mysql_collate='utf8mb4_0900_ai_ci',
    )
    op.create_index('ix_audit_events_entity_type_entity_id_occurred_at', 'audit_events', ['entity_type', 'entity_id', 'occurred_at'])
    op.create_index('ix_audit_events_actor_user_id', 'audit_events', ['actor_user_id'])


def downgrade() -> None:
    op.drop_table('audit_events')
    op.drop_table('document_sequences')
    op.drop_table('business_settings')
    op.drop_table('module_entitlements')
    op.drop_table('business_profile')
    op.drop_table('file_assets')
    op.drop_table('refresh_sessions')
    op.drop_table('role_permissions')
    op.drop_table('user_roles')
    op.drop_table('permissions')
    op.drop_table('roles')
    op.drop_table('users')
