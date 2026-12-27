"""Create messaging tables

Revision ID: 0010
Revises: 0009
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import mysql

revision = '0010'
down_revision = '0009'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        'notification_templates',
        sa.Column('id', mysql.BIGINT(unsigned=True), primary_key=True, autoincrement=True, nullable=False),
        sa.Column('template_code', sa.String(80), nullable=False),
        sa.Column('channel_code', sa.String(20), nullable=False),
        sa.Column('language_code', sa.String(10), nullable=False),
        sa.Column('subject', sa.String(200), nullable=True),
        sa.Column('body_template', sa.Text(), nullable=False),
        sa.Column('is_active', sa.Boolean(), nullable=False, server_default=sa.text('1')),
        sa.Column('updated_at', mysql.DATETIME(fsp=6), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6)")),
        sa.UniqueConstraint('template_code', 'channel_code', 'language_code', name='uq_notification_templates_template_code_channel_code_la_ac29e5ee'),
        mysql_engine='InnoDB',
        mysql_charset='utf8mb4',
        mysql_collate='utf8mb4_0900_ai_ci',
    )
    op.create_table(
        'notification_outbox',
        sa.Column('id', mysql.BIGINT(unsigned=True), primary_key=True, autoincrement=True, nullable=False),
        sa.Column('event_key', sa.String(150), nullable=False),
        sa.Column('customer_id', mysql.BIGINT(unsigned=True), nullable=True),
        sa.Column('channel_code', sa.String(20), nullable=False),
        sa.Column('recipient', sa.String(254), nullable=False),
        sa.Column('template_code', sa.String(80), nullable=False),
        sa.Column('payload_json', sa.JSON(), nullable=False),
        sa.Column('status', sa.String(20), nullable=False, server_default=sa.text("'PENDING'")),
        sa.Column('available_at', mysql.DATETIME(fsp=6), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP(6)")),
        sa.Column('created_at', mysql.DATETIME(fsp=6), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP(6)")),
        sa.UniqueConstraint('event_key', name='uq_notification_outbox_event_key'),
        sa.ForeignKeyConstraint(['customer_id'], ["customers.id"], name='fk_notification_outbox_customer_id'),
        mysql_engine='InnoDB',
        mysql_charset='utf8mb4',
        mysql_collate='utf8mb4_0900_ai_ci',
    )
    op.create_index('ix_notification_outbox_status_available_at', 'notification_outbox', ['status', 'available_at'])
    op.create_index('ix_notification_outbox_customer_id', 'notification_outbox', ['customer_id'])
    op.create_table(
        'notification_attempts',
        sa.Column('id', mysql.BIGINT(unsigned=True), primary_key=True, autoincrement=True, nullable=False),
        sa.Column('outbox_id', mysql.BIGINT(unsigned=True), nullable=False),
        sa.Column('attempt_no', sa.Integer(), nullable=False),
        sa.Column('provider_name', sa.String(40), nullable=False),
        sa.Column('provider_message_id', sa.String(150), nullable=True),
        sa.Column('status', sa.String(20), nullable=False),
        sa.Column('error_code', sa.String(50), nullable=True),
        sa.Column('error_message', sa.String(500), nullable=True),
        sa.Column('attempted_at', mysql.DATETIME(fsp=6), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP(6)")),
        sa.Column('delivered_at', mysql.DATETIME(fsp=6), nullable=True),
        sa.UniqueConstraint('outbox_id', 'attempt_no', name='uq_notification_attempts_outbox_id_attempt_no'),
        sa.ForeignKeyConstraint(['outbox_id'], ["notification_outbox.id"], name='fk_notification_attempts_outbox_id'),
        mysql_engine='InnoDB',
        mysql_charset='utf8mb4',
        mysql_collate='utf8mb4_0900_ai_ci',
    )


def downgrade() -> None:
    op.drop_table('notification_attempts')
    op.drop_table('notification_outbox')
    op.drop_table('notification_templates')
