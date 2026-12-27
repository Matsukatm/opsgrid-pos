"""Create catalogue tables

Revision ID: 0003
Revises: 0002
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import mysql

revision = '0003'
down_revision = '0002'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        'service_categories',
        sa.Column('id', mysql.BIGINT(unsigned=True), primary_key=True, autoincrement=True, nullable=False),
        sa.Column('category_code', sa.String(50), nullable=False),
        sa.Column('name', sa.String(120), nullable=False),
        sa.Column('module_code', sa.String(50), nullable=False),
        sa.Column('is_active', sa.Boolean(), nullable=False, server_default=sa.text('1')),
        sa.UniqueConstraint('category_code', name='uq_service_categories_category_code'),
        mysql_engine='InnoDB',
        mysql_charset='utf8mb4',
        mysql_collate='utf8mb4_0900_ai_ci',
    )
    op.create_table(
        'services',
        sa.Column('id', mysql.BIGINT(unsigned=True), primary_key=True, autoincrement=True, nullable=False),
        sa.Column('service_category_id', mysql.BIGINT(unsigned=True), nullable=True),
        sa.Column('service_code', sa.String(50), nullable=False),
        sa.Column('module_code', sa.String(50), nullable=False),
        sa.Column('name', sa.String(150), nullable=False),
        sa.Column('description', sa.Text(), nullable=True),
        sa.Column('pricing_model', sa.String(30), nullable=False),
        sa.Column('default_duration_minutes', sa.Integer(), nullable=True),
        sa.Column('is_active', sa.Boolean(), nullable=False, server_default=sa.text('1')),
        sa.UniqueConstraint('service_code', name='uq_services_service_code'),
        sa.ForeignKeyConstraint(['service_category_id'], ["service_categories.id"], name='fk_services_service_category_id'),
        sa.CheckConstraint('default_duration_minutes IS NULL OR default_duration_minutes > 0', name='ck_services_duration'),
        mysql_engine='InnoDB',
        mysql_charset='utf8mb4',
        mysql_collate='utf8mb4_0900_ai_ci',
    )
    op.create_index('ix_services_service_category_id', 'services', ['service_category_id'])
    op.create_table(
        'service_prices',
        sa.Column('id', mysql.BIGINT(unsigned=True), primary_key=True, autoincrement=True, nullable=False),
        sa.Column('service_id', mysql.BIGINT(unsigned=True), nullable=False),
        sa.Column('amount', sa.Numeric(12, 2), nullable=True),
        sa.Column('rate_per_sqm', sa.Numeric(12, 2), nullable=True),
        sa.Column('currency_code', sa.CHAR(3), nullable=False),
        sa.Column('effective_from', mysql.DATETIME(fsp=6), nullable=False),
        sa.Column('effective_to', mysql.DATETIME(fsp=6), nullable=True),
        sa.Column('tax_rate', sa.Numeric(7, 4), nullable=True),
        sa.Column('is_public', sa.Boolean(), nullable=False, server_default=sa.text('0')),
        sa.Column('created_at', mysql.DATETIME(fsp=6), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP(6)")),
        sa.ForeignKeyConstraint(['service_id'], ["services.id"], name='fk_service_prices_service_id'),
        sa.CheckConstraint('amount IS NOT NULL OR rate_per_sqm IS NOT NULL', name='ck_service_prices_has_price'),
        sa.CheckConstraint('COALESCE(amount,0) >= 0 AND COALESCE(rate_per_sqm,0) >= 0', name='ck_service_prices_nonneg'),
        sa.CheckConstraint('effective_to IS NULL OR effective_to > effective_from', name='ck_service_prices_period'),
        mysql_engine='InnoDB',
        mysql_charset='utf8mb4',
        mysql_collate='utf8mb4_0900_ai_ci',
    )
    op.create_index('ix_service_prices_service_id_effective_from', 'service_prices', ['service_id', 'effective_from'])


def downgrade() -> None:
    op.drop_table('service_prices')
    op.drop_table('services')
    op.drop_table('service_categories')
