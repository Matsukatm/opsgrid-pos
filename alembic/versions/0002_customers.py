"""Create customers tables

Revision ID: 0002
Revises: 0001
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import mysql

revision = '0002'
down_revision = '0001'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        'customers',
        sa.Column('id', mysql.BIGINT(unsigned=True), primary_key=True, autoincrement=True, nullable=False),
        sa.Column('customer_ref', sa.String(40), nullable=False),
        sa.Column('full_name', sa.String(150), nullable=False),
        sa.Column('email', sa.String(254), nullable=True),
        sa.Column('notes', sa.Text(), nullable=True),
        sa.Column('is_active', sa.Boolean(), nullable=False, server_default=sa.text('1')),
        sa.Column('created_at', mysql.DATETIME(fsp=6), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP(6)")),
        sa.Column('updated_at', mysql.DATETIME(fsp=6), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6)")),
        sa.UniqueConstraint('customer_ref', name='uq_customers_customer_ref'),
        mysql_engine='InnoDB',
        mysql_charset='utf8mb4',
        mysql_collate='utf8mb4_0900_ai_ci',
    )
    op.create_index('ix_customers_full_name', 'customers', ['full_name'])
    op.create_table(
        'customer_phones',
        sa.Column('id', mysql.BIGINT(unsigned=True), primary_key=True, autoincrement=True, nullable=False),
        sa.Column('customer_id', mysql.BIGINT(unsigned=True), nullable=False),
        sa.Column('phone_e164', sa.String(20), nullable=False),
        sa.Column('label', sa.String(40), nullable=True),
        sa.Column('is_primary', sa.Boolean(), nullable=False, server_default=sa.text('0')),
        sa.Column('verified_at', mysql.DATETIME(fsp=6), nullable=True),
        sa.Column('primary_key_guard', mysql.BIGINT(unsigned=True), sa.Computed('CASE WHEN is_primary = 1 THEN customer_id END', persisted=True), nullable=True),
        sa.UniqueConstraint('customer_id', 'phone_e164', name='uq_customer_phones_customer_id_phone_e164'),
        sa.UniqueConstraint('primary_key_guard', name='uq_customer_phones_primary_key_guard'),
        sa.ForeignKeyConstraint(['customer_id'], ["customers.id"], name='fk_customer_phones_customer_id'),
        mysql_engine='InnoDB',
        mysql_charset='utf8mb4',
        mysql_collate='utf8mb4_0900_ai_ci',
    )
    op.create_index('ix_customer_phones_phone_e164', 'customer_phones', ['phone_e164'])
    op.create_table(
        'customer_addresses',
        sa.Column('id', mysql.BIGINT(unsigned=True), primary_key=True, autoincrement=True, nullable=False),
        sa.Column('customer_id', mysql.BIGINT(unsigned=True), nullable=False),
        sa.Column('label', sa.String(40), nullable=True),
        sa.Column('address_text', sa.Text(), nullable=False),
        sa.Column('landmark', sa.String(255), nullable=True),
        sa.Column('latitude', sa.Numeric(10, 7), nullable=True),
        sa.Column('longitude', sa.Numeric(10, 7), nullable=True),
        sa.Column('is_default', sa.Boolean(), nullable=False, server_default=sa.text('0')),
        sa.Column('created_at', mysql.DATETIME(fsp=6), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP(6)")),
        sa.ForeignKeyConstraint(['customer_id'], ["customers.id"], name='fk_customer_addresses_customer_id'),
        mysql_engine='InnoDB',
        mysql_charset='utf8mb4',
        mysql_collate='utf8mb4_0900_ai_ci',
    )
    op.create_index('ix_customer_addresses_customer_id', 'customer_addresses', ['customer_id'])
    op.create_table(
        'customer_contact_preferences',
        sa.Column('id', mysql.BIGINT(unsigned=True), primary_key=True, autoincrement=True, nullable=False),
        sa.Column('customer_id', mysql.BIGINT(unsigned=True), nullable=False),
        sa.Column('channel_code', sa.String(20), nullable=False),
        sa.Column('operational_allowed', sa.Boolean(), nullable=False, server_default=sa.text('1')),
        sa.Column('marketing_allowed', sa.Boolean(), nullable=False, server_default=sa.text('0')),
        sa.Column('updated_at', mysql.DATETIME(fsp=6), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6)")),
        sa.UniqueConstraint('customer_id', 'channel_code', name='uq_customer_contact_preferences_customer_id_channel_code'),
        sa.ForeignKeyConstraint(['customer_id'], ["customers.id"], name='fk_customer_contact_preferences_customer_id'),
        mysql_engine='InnoDB',
        mysql_charset='utf8mb4',
        mysql_collate='utf8mb4_0900_ai_ci',
    )
    op.create_table(
        'public_verification_tokens',
        sa.Column('id', mysql.BIGINT(unsigned=True), primary_key=True, autoincrement=True, nullable=False),
        sa.Column('subject_type', sa.String(40), nullable=False),
        sa.Column('subject_id', mysql.BIGINT(unsigned=True), nullable=False),
        sa.Column('phone_e164', sa.String(20), nullable=False),
        sa.Column('token_hash', sa.CHAR(64), nullable=False),
        sa.Column('purpose', sa.String(40), nullable=False),
        sa.Column('expires_at', mysql.DATETIME(fsp=6), nullable=False),
        sa.Column('consumed_at', mysql.DATETIME(fsp=6), nullable=True),
        sa.Column('attempt_count', sa.Integer(), nullable=False, server_default=sa.text('0')),
        sa.Column('created_at', mysql.DATETIME(fsp=6), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP(6)")),
        sa.CheckConstraint('attempt_count >= 0', name='ck_public_verification_tokens_attempts'),
        mysql_engine='InnoDB',
        mysql_charset='utf8mb4',
        mysql_collate='utf8mb4_0900_ai_ci',
    )
    op.create_index('ix_public_verification_tokens_phone_e164_purpose_expires_at', 'public_verification_tokens', ['phone_e164', 'purpose', 'expires_at'])


def downgrade() -> None:
    op.drop_table('public_verification_tokens')
    op.drop_table('customer_contact_preferences')
    op.drop_table('customer_addresses')
    op.drop_table('customer_phones')
    op.drop_table('customers')
