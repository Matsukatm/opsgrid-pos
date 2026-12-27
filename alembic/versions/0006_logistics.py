"""Create logistics tables

Revision ID: 0006
Revises: 0005
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import mysql

revision = '0006'
down_revision = '0005'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        'collections',
        sa.Column('id', mysql.BIGINT(unsigned=True), primary_key=True, autoincrement=True, nullable=False),
        sa.Column('carpet_order_id', mysql.BIGINT(unsigned=True), nullable=False),
        sa.Column('dispatch_id', mysql.BIGINT(unsigned=True), nullable=True),
        sa.Column('collected_by', mysql.BIGINT(unsigned=True), nullable=False),
        sa.Column('collected_at', mysql.DATETIME(fsp=6), nullable=False),
        sa.Column('collection_notes', sa.Text(), nullable=True),
        sa.UniqueConstraint('id', 'carpet_order_id', name='uq_collections_id_carpet_order_id'),
        sa.ForeignKeyConstraint(['carpet_order_id'], ["carpet_orders.id"], name='fk_collections_carpet_order_id'),
        sa.ForeignKeyConstraint(['dispatch_id'], ["pickup_dispatches.id"], name='fk_collections_dispatch_id'),
        sa.ForeignKeyConstraint(['collected_by'], ["users.id"], name='fk_collections_collected_by'),
        mysql_engine='InnoDB',
        mysql_charset='utf8mb4',
        mysql_collate='utf8mb4_0900_ai_ci',
    )
    op.create_index('ix_collections_carpet_order_id', 'collections', ['carpet_order_id'])
    op.create_index('ix_collections_dispatch_id', 'collections', ['dispatch_id'])
    op.create_index('ix_collections_collected_by', 'collections', ['collected_by'])
    op.create_table(
        'collection_items',
        sa.Column('collection_id', mysql.BIGINT(unsigned=True), primary_key=True, autoincrement=False, nullable=False),
        sa.Column('carpet_item_id', mysql.BIGINT(unsigned=True), primary_key=True, autoincrement=False, nullable=False),
        sa.Column('carpet_order_id', mysql.BIGINT(unsigned=True), nullable=False),
        sa.UniqueConstraint('carpet_item_id', name='uq_collection_items_carpet_item_id'),
        sa.ForeignKeyConstraint(['collection_id', 'carpet_order_id'], ['collections.id', 'collections.carpet_order_id'], name='fk_collection_items_collection_id_carpet_order_id'),
        sa.ForeignKeyConstraint(['carpet_item_id', 'carpet_order_id'], ['carpet_items.id', 'carpet_items.carpet_order_id'], name='fk_collection_items_carpet_item_id_carpet_order_id'),
        mysql_engine='InnoDB',
        mysql_charset='utf8mb4',
        mysql_collate='utf8mb4_0900_ai_ci',
    )
    op.create_table(
        'deliveries',
        sa.Column('id', mysql.BIGINT(unsigned=True), primary_key=True, autoincrement=True, nullable=False),
        sa.Column('delivery_ref', sa.String(40), nullable=False),
        sa.Column('carpet_order_id', mysql.BIGINT(unsigned=True), nullable=False),
        sa.Column('fulfillment_method', sa.String(30), nullable=False),
        sa.Column('assigned_user_id', mysql.BIGINT(unsigned=True), nullable=True),
        sa.Column('recipient_name', sa.String(150), nullable=True),
        sa.Column('recipient_phone', sa.String(20), nullable=True),
        sa.Column('destination_snapshot', sa.Text(), nullable=True),
        sa.Column('dispatched_at', mysql.DATETIME(fsp=6), nullable=True),
        sa.Column('completed_at', mysql.DATETIME(fsp=6), nullable=True),
        sa.Column('delivery_status', sa.String(30), nullable=False),
        sa.Column('proof_reference', sa.String(255), nullable=True),
        sa.Column('notes', sa.Text(), nullable=True),
        sa.UniqueConstraint('delivery_ref', name='uq_deliveries_delivery_ref'),
        sa.UniqueConstraint('id', 'carpet_order_id', name='uq_deliveries_id_carpet_order_id'),
        sa.ForeignKeyConstraint(['carpet_order_id'], ["carpet_orders.id"], name='fk_deliveries_carpet_order_id'),
        sa.ForeignKeyConstraint(['assigned_user_id'], ["users.id"], name='fk_deliveries_assigned_user_id'),
        mysql_engine='InnoDB',
        mysql_charset='utf8mb4',
        mysql_collate='utf8mb4_0900_ai_ci',
    )
    op.create_index('ix_deliveries_carpet_order_id', 'deliveries', ['carpet_order_id'])
    op.create_index('ix_deliveries_assigned_user_id', 'deliveries', ['assigned_user_id'])
    op.create_table(
        'delivery_items',
        sa.Column('delivery_id', mysql.BIGINT(unsigned=True), primary_key=True, autoincrement=False, nullable=False),
        sa.Column('carpet_item_id', mysql.BIGINT(unsigned=True), primary_key=True, autoincrement=False, nullable=False),
        sa.Column('carpet_order_id', mysql.BIGINT(unsigned=True), nullable=False),
        sa.ForeignKeyConstraint(['delivery_id', 'carpet_order_id'], ['deliveries.id', 'deliveries.carpet_order_id'], name='fk_delivery_items_delivery_id_carpet_order_id'),
        sa.ForeignKeyConstraint(['carpet_item_id', 'carpet_order_id'], ['carpet_items.id', 'carpet_items.carpet_order_id'], name='fk_delivery_items_carpet_item_id_carpet_order_id'),
        mysql_engine='InnoDB',
        mysql_charset='utf8mb4',
        mysql_collate='utf8mb4_0900_ai_ci',
    )
    op.create_index('ix_delivery_items_carpet_item_id_carpet_order_id', 'delivery_items', ['carpet_item_id', 'carpet_order_id'])
    op.create_table(
        'carpet_releases',
        sa.Column('id', mysql.BIGINT(unsigned=True), primary_key=True, autoincrement=True, nullable=False),
        sa.Column('delivery_id', mysql.BIGINT(unsigned=True), nullable=False),
        sa.Column('carpet_item_id', mysql.BIGINT(unsigned=True), nullable=False),
        sa.Column('released_by', mysql.BIGINT(unsigned=True), nullable=False),
        sa.Column('released_at', mysql.DATETIME(fsp=6), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP(6)")),
        sa.Column('override_reason', sa.String(500), nullable=True),
        sa.Column('voided_at', mysql.DATETIME(fsp=6), nullable=True),
        sa.Column('voided_by', mysql.BIGINT(unsigned=True), nullable=True),
        sa.Column('void_reason', sa.String(500), nullable=True),
        sa.Column('active_item_id', mysql.BIGINT(unsigned=True), sa.Computed('CASE WHEN voided_at IS NULL THEN carpet_item_id END', persisted=True), nullable=True),
        sa.UniqueConstraint('active_item_id', name='uq_carpet_releases_active_item_id'),
        sa.ForeignKeyConstraint(['released_by'], ["users.id"], name='fk_carpet_releases_released_by'),
        sa.ForeignKeyConstraint(['voided_by'], ["users.id"], name='fk_carpet_releases_voided_by'),
        sa.ForeignKeyConstraint(['delivery_id', 'carpet_item_id'], ['delivery_items.delivery_id', 'delivery_items.carpet_item_id'], name='fk_carpet_releases_delivery_id_carpet_item_id'),
        sa.CheckConstraint('(voided_at IS NULL) = (void_reason IS NULL)', name='ck_carpet_releases_void'),
        mysql_engine='InnoDB',
        mysql_charset='utf8mb4',
        mysql_collate='utf8mb4_0900_ai_ci',
    )
    op.create_index('ix_carpet_releases_released_by', 'carpet_releases', ['released_by'])
    op.create_index('ix_carpet_releases_voided_by', 'carpet_releases', ['voided_by'])
    op.create_index('ix_carpet_releases_delivery_id_carpet_item_id', 'carpet_releases', ['delivery_id', 'carpet_item_id'])


def downgrade() -> None:
    op.drop_table('carpet_releases')
    op.drop_table('delivery_items')
    op.drop_table('deliveries')
    op.drop_table('collection_items')
    op.drop_table('collections')
