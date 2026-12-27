"""Create carwash tables

Revision ID: 0007
Revises: 0006
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import mysql

revision = '0007'
down_revision = '0006'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        'vehicles',
        sa.Column('id', mysql.BIGINT(unsigned=True), primary_key=True, autoincrement=True, nullable=False),
        sa.Column('registration_no', sa.String(20), nullable=False),
        sa.Column('registration_normalized', sa.String(20), nullable=False),
        sa.Column('vehicle_type', sa.String(40), nullable=False),
        sa.Column('make', sa.String(60), nullable=True),
        sa.Column('model', sa.String(60), nullable=True),
        sa.Column('color', sa.String(40), nullable=True),
        sa.Column('notes', sa.Text(), nullable=True),
        sa.Column('created_at', mysql.DATETIME(fsp=6), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP(6)")),
        sa.Column('updated_at', mysql.DATETIME(fsp=6), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6)")),
        sa.UniqueConstraint('registration_normalized', name='uq_vehicles_registration_normalized'),
        mysql_engine='InnoDB',
        mysql_charset='utf8mb4',
        mysql_collate='utf8mb4_0900_ai_ci',
    )
    op.create_table(
        'vehicle_ownerships',
        sa.Column('id', mysql.BIGINT(unsigned=True), primary_key=True, autoincrement=True, nullable=False),
        sa.Column('vehicle_id', mysql.BIGINT(unsigned=True), nullable=False),
        sa.Column('customer_id', mysql.BIGINT(unsigned=True), nullable=False),
        sa.Column('started_at', mysql.DATETIME(fsp=6), nullable=False),
        sa.Column('ended_at', mysql.DATETIME(fsp=6), nullable=True),
        sa.Column('recorded_by', mysql.BIGINT(unsigned=True), nullable=False),
        sa.Column('change_reason', sa.String(500), nullable=True),
        sa.Column('current_vehicle_id', mysql.BIGINT(unsigned=True), sa.Computed('CASE WHEN ended_at IS NULL THEN vehicle_id END', persisted=True), nullable=True),
        sa.UniqueConstraint('current_vehicle_id', name='uq_vehicle_ownerships_current_vehicle_id'),
        sa.ForeignKeyConstraint(['vehicle_id'], ["vehicles.id"], name='fk_vehicle_ownerships_vehicle_id'),
        sa.ForeignKeyConstraint(['customer_id'], ["customers.id"], name='fk_vehicle_ownerships_customer_id'),
        sa.ForeignKeyConstraint(['recorded_by'], ["users.id"], name='fk_vehicle_ownerships_recorded_by'),
        sa.CheckConstraint('ended_at IS NULL OR ended_at >= started_at', name='ck_vehicle_ownerships_period'),
        mysql_engine='InnoDB',
        mysql_charset='utf8mb4',
        mysql_collate='utf8mb4_0900_ai_ci',
    )
    op.create_index('ix_vehicle_ownerships_vehicle_id', 'vehicle_ownerships', ['vehicle_id'])
    op.create_index('ix_vehicle_ownerships_customer_id', 'vehicle_ownerships', ['customer_id'])
    op.create_index('ix_vehicle_ownerships_recorded_by', 'vehicle_ownerships', ['recorded_by'])
    op.create_table(
        'business_hours',
        sa.Column('id', mysql.BIGINT(unsigned=True), primary_key=True, autoincrement=True, nullable=False),
        sa.Column('day_of_week', sa.Integer(), nullable=False),
        sa.Column('opens_at', sa.Time(), nullable=False),
        sa.Column('closes_at', sa.Time(), nullable=False),
        sa.Column('effective_from', sa.Date(), nullable=False),
        sa.Column('effective_to', sa.Date(), nullable=True),
        sa.UniqueConstraint('day_of_week', 'effective_from', 'opens_at', name='uq_business_hours_day_of_week_effective_from_opens_at'),
        sa.CheckConstraint('day_of_week BETWEEN 1 AND 7', name='ck_business_hours_day'),
        sa.CheckConstraint('closes_at > opens_at', name='ck_business_hours_hours'),
        sa.CheckConstraint('effective_to IS NULL OR effective_to >= effective_from', name='ck_business_hours_period'),
        mysql_engine='InnoDB',
        mysql_charset='utf8mb4',
        mysql_collate='utf8mb4_0900_ai_ci',
    )
    op.create_table(
        'business_hour_exceptions',
        sa.Column('id', mysql.BIGINT(unsigned=True), primary_key=True, autoincrement=True, nullable=False),
        sa.Column('exception_date', sa.Date(), nullable=False),
        sa.Column('is_closed', sa.Boolean(), nullable=False, server_default=sa.text('0')),
        sa.Column('opens_at', sa.Time(), nullable=True),
        sa.Column('closes_at', sa.Time(), nullable=True),
        sa.Column('reason', sa.String(255), nullable=True),
        sa.UniqueConstraint('exception_date', name='uq_business_hour_exceptions_exception_date'),
        sa.CheckConstraint('is_closed = 1 OR (opens_at IS NOT NULL AND closes_at IS NOT NULL AND closes_at > opens_at)', name='ck_business_hour_exceptions_hours'),
        mysql_engine='InnoDB',
        mysql_charset='utf8mb4',
        mysql_collate='utf8mb4_0900_ai_ci',
    )
    op.create_table(
        'wash_bays',
        sa.Column('id', mysql.BIGINT(unsigned=True), primary_key=True, autoincrement=True, nullable=False),
        sa.Column('bay_code', sa.String(30), nullable=False),
        sa.Column('name', sa.String(100), nullable=False),
        sa.Column('is_active', sa.Boolean(), nullable=False, server_default=sa.text('1')),
        sa.UniqueConstraint('bay_code', name='uq_wash_bays_bay_code'),
        mysql_engine='InnoDB',
        mysql_charset='utf8mb4',
        mysql_collate='utf8mb4_0900_ai_ci',
    )
    op.create_table(
        'car_wash_bookings',
        sa.Column('id', mysql.BIGINT(unsigned=True), primary_key=True, autoincrement=True, nullable=False),
        sa.Column('booking_ref', sa.String(40), nullable=False),
        sa.Column('customer_id', mysql.BIGINT(unsigned=True), nullable=False),
        sa.Column('vehicle_id', mysql.BIGINT(unsigned=True), nullable=False),
        sa.Column('preferred_start', mysql.DATETIME(fsp=6), nullable=False),
        sa.Column('preferred_end', mysql.DATETIME(fsp=6), nullable=False),
        sa.Column('status', sa.String(30), nullable=False),
        sa.Column('source_code', sa.String(30), nullable=False),
        sa.Column('customer_instructions', sa.Text(), nullable=True),
        sa.Column('approved_by', mysql.BIGINT(unsigned=True), nullable=True),
        sa.Column('approved_at', mysql.DATETIME(fsp=6), nullable=True),
        sa.Column('version_no', sa.Integer(), nullable=False, server_default=sa.text("1")),
        sa.Column('created_at', mysql.DATETIME(fsp=6), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP(6)")),
        sa.UniqueConstraint('booking_ref', name='uq_car_wash_bookings_booking_ref'),
        sa.ForeignKeyConstraint(['customer_id'], ["customers.id"], name='fk_car_wash_bookings_customer_id'),
        sa.ForeignKeyConstraint(['vehicle_id'], ["vehicles.id"], name='fk_car_wash_bookings_vehicle_id'),
        sa.ForeignKeyConstraint(['approved_by'], ["users.id"], name='fk_car_wash_bookings_approved_by'),
        sa.CheckConstraint('preferred_end > preferred_start', name='ck_car_wash_bookings_period'),
        mysql_engine='InnoDB',
        mysql_charset='utf8mb4',
        mysql_collate='utf8mb4_0900_ai_ci',
    )
    op.create_index('ix_car_wash_bookings_preferred_start_status', 'car_wash_bookings', ['preferred_start', 'status'])
    op.create_index('ix_car_wash_bookings_customer_id', 'car_wash_bookings', ['customer_id'])
    op.create_index('ix_car_wash_bookings_vehicle_id', 'car_wash_bookings', ['vehicle_id'])
    op.create_index('ix_car_wash_bookings_approved_by', 'car_wash_bookings', ['approved_by'])
    op.create_table(
        'booking_status_history',
        sa.Column('id', mysql.BIGINT(unsigned=True), primary_key=True, autoincrement=True, nullable=False),
        sa.Column('booking_id', mysql.BIGINT(unsigned=True), nullable=False),
        sa.Column('from_status', sa.String(30), nullable=True),
        sa.Column('to_status', sa.String(30), nullable=False),
        sa.Column('changed_by', mysql.BIGINT(unsigned=True), nullable=True),
        sa.Column('notes', sa.String(500), nullable=True),
        sa.Column('changed_at', mysql.DATETIME(fsp=6), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP(6)")),
        sa.ForeignKeyConstraint(['booking_id'], ["car_wash_bookings.id"], name='fk_booking_status_history_booking_id'),
        sa.ForeignKeyConstraint(['changed_by'], ["users.id"], name='fk_booking_status_history_changed_by'),
        mysql_engine='InnoDB',
        mysql_charset='utf8mb4',
        mysql_collate='utf8mb4_0900_ai_ci',
    )
    op.create_index('ix_booking_status_history_booking_id', 'booking_status_history', ['booking_id'])
    op.create_index('ix_booking_status_history_changed_by', 'booking_status_history', ['changed_by'])
    op.create_table(
        'booking_services',
        sa.Column('id', mysql.BIGINT(unsigned=True), primary_key=True, autoincrement=True, nullable=False),
        sa.Column('booking_id', mysql.BIGINT(unsigned=True), nullable=False),
        sa.Column('service_id', mysql.BIGINT(unsigned=True), nullable=False),
        sa.Column('service_name_snapshot', sa.String(150), nullable=False),
        sa.Column('quantity', sa.Numeric(8, 2), nullable=False),
        sa.Column('unit_price_snapshot', sa.Numeric(12, 2), nullable=False),
        sa.Column('duration_minutes_snapshot', sa.Integer(), nullable=False),
        sa.Column('line_total', sa.Numeric(12, 2), nullable=False),
        sa.ForeignKeyConstraint(['booking_id'], ["car_wash_bookings.id"], name='fk_booking_services_booking_id'),
        sa.ForeignKeyConstraint(['service_id'], ["services.id"], name='fk_booking_services_service_id'),
        sa.CheckConstraint('quantity > 0 AND unit_price_snapshot >= 0 AND duration_minutes_snapshot > 0 AND line_total >= 0', name='ck_booking_services_values'),
        mysql_engine='InnoDB',
        mysql_charset='utf8mb4',
        mysql_collate='utf8mb4_0900_ai_ci',
    )
    op.create_index('ix_booking_services_booking_id', 'booking_services', ['booking_id'])
    op.create_index('ix_booking_services_service_id', 'booking_services', ['service_id'])
    op.create_table(
        'service_jobs',
        sa.Column('id', mysql.BIGINT(unsigned=True), primary_key=True, autoincrement=True, nullable=False),
        sa.Column('job_ref', sa.String(40), nullable=False),
        sa.Column('booking_id', mysql.BIGINT(unsigned=True), nullable=True),
        sa.Column('customer_id', mysql.BIGINT(unsigned=True), nullable=False),
        sa.Column('vehicle_id', mysql.BIGINT(unsigned=True), nullable=False),
        sa.Column('job_status', sa.String(30), nullable=False),
        sa.Column('checked_in_at', mysql.DATETIME(fsp=6), nullable=False),
        sa.Column('started_at', mysql.DATETIME(fsp=6), nullable=True),
        sa.Column('completed_at', mysql.DATETIME(fsp=6), nullable=True),
        sa.Column('handed_over_at', mysql.DATETIME(fsp=6), nullable=True),
        sa.Column('created_by', mysql.BIGINT(unsigned=True), nullable=False),
        sa.Column('version_no', sa.Integer(), nullable=False, server_default=sa.text("1")),
        sa.UniqueConstraint('job_ref', name='uq_service_jobs_job_ref'),
        sa.UniqueConstraint('booking_id', name='uq_service_jobs_booking_id'),
        sa.ForeignKeyConstraint(['booking_id'], ["car_wash_bookings.id"], name='fk_service_jobs_booking_id'),
        sa.ForeignKeyConstraint(['customer_id'], ["customers.id"], name='fk_service_jobs_customer_id'),
        sa.ForeignKeyConstraint(['vehicle_id'], ["vehicles.id"], name='fk_service_jobs_vehicle_id'),
        sa.ForeignKeyConstraint(['created_by'], ["users.id"], name='fk_service_jobs_created_by'),
        mysql_engine='InnoDB',
        mysql_charset='utf8mb4',
        mysql_collate='utf8mb4_0900_ai_ci',
    )
    op.create_index('ix_service_jobs_job_status_checked_in_at', 'service_jobs', ['job_status', 'checked_in_at'])
    op.create_index('ix_service_jobs_customer_id', 'service_jobs', ['customer_id'])
    op.create_index('ix_service_jobs_vehicle_id', 'service_jobs', ['vehicle_id'])
    op.create_index('ix_service_jobs_created_by', 'service_jobs', ['created_by'])
    op.create_table(
        'bay_slot_claims',
        sa.Column('id', mysql.BIGINT(unsigned=True), primary_key=True, autoincrement=True, nullable=False),
        sa.Column('bay_id', mysql.BIGINT(unsigned=True), nullable=False),
        sa.Column('slot_start', mysql.DATETIME(fsp=6), nullable=False),
        sa.Column('slot_end', mysql.DATETIME(fsp=6), nullable=False),
        sa.Column('booking_id', mysql.BIGINT(unsigned=True), nullable=True),
        sa.Column('service_job_id', mysql.BIGINT(unsigned=True), nullable=True),
        sa.Column('claimed_at', mysql.DATETIME(fsp=6), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP(6)")),
        sa.Column('released_at', mysql.DATETIME(fsp=6), nullable=True),
        sa.Column('active_flag', sa.Integer(), sa.Computed('CASE WHEN released_at IS NULL THEN 1 END', persisted=True), nullable=True),
        sa.UniqueConstraint('bay_id', 'slot_start', 'active_flag', name='uq_bay_slot_claims_bay_id_slot_start_active_flag'),
        sa.ForeignKeyConstraint(['bay_id'], ["wash_bays.id"], name='fk_bay_slot_claims_bay_id'),
        sa.ForeignKeyConstraint(['booking_id'], ["car_wash_bookings.id"], name='fk_bay_slot_claims_booking_id'),
        sa.ForeignKeyConstraint(['service_job_id'], ["service_jobs.id"], name='fk_bay_slot_claims_service_job_id'),
        sa.CheckConstraint('slot_end > slot_start', name='ck_bay_slot_claims_period'),
        sa.CheckConstraint('(booking_id IS NULL) <> (service_job_id IS NULL)', name='ck_bay_slot_claims_subject'),
        mysql_engine='InnoDB',
        mysql_charset='utf8mb4',
        mysql_collate='utf8mb4_0900_ai_ci',
    )
    op.create_index('ix_bay_slot_claims_booking_id', 'bay_slot_claims', ['booking_id'])
    op.create_index('ix_bay_slot_claims_service_job_id', 'bay_slot_claims', ['service_job_id'])
    op.create_table(
        'service_job_lines',
        sa.Column('id', mysql.BIGINT(unsigned=True), primary_key=True, autoincrement=True, nullable=False),
        sa.Column('service_job_id', mysql.BIGINT(unsigned=True), nullable=False),
        sa.Column('service_id', mysql.BIGINT(unsigned=True), nullable=True),
        sa.Column('description_snapshot', sa.String(255), nullable=False),
        sa.Column('quantity', sa.Numeric(8, 2), nullable=False),
        sa.Column('unit_price_snapshot', sa.Numeric(12, 2), nullable=False),
        sa.Column('line_total', sa.Numeric(12, 2), nullable=False),
        sa.Column('added_at', mysql.DATETIME(fsp=6), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP(6)")),
        sa.ForeignKeyConstraint(['service_job_id'], ["service_jobs.id"], name='fk_service_job_lines_service_job_id'),
        sa.ForeignKeyConstraint(['service_id'], ["services.id"], name='fk_service_job_lines_service_id'),
        sa.CheckConstraint('quantity > 0 AND unit_price_snapshot >= 0 AND line_total >= 0', name='ck_service_job_lines_values'),
        mysql_engine='InnoDB',
        mysql_charset='utf8mb4',
        mysql_collate='utf8mb4_0900_ai_ci',
    )
    op.create_index('ix_service_job_lines_service_job_id', 'service_job_lines', ['service_job_id'])
    op.create_index('ix_service_job_lines_service_id', 'service_job_lines', ['service_id'])
    op.create_table(
        'job_assignments',
        sa.Column('id', mysql.BIGINT(unsigned=True), primary_key=True, autoincrement=True, nullable=False),
        sa.Column('service_job_id', mysql.BIGINT(unsigned=True), nullable=False),
        sa.Column('user_id', mysql.BIGINT(unsigned=True), nullable=False),
        sa.Column('assignment_role', sa.String(30), nullable=False),
        sa.Column('assigned_at', mysql.DATETIME(fsp=6), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP(6)")),
        sa.Column('ended_at', mysql.DATETIME(fsp=6), nullable=True),
        sa.ForeignKeyConstraint(['service_job_id'], ["service_jobs.id"], name='fk_job_assignments_service_job_id'),
        sa.ForeignKeyConstraint(['user_id'], ["users.id"], name='fk_job_assignments_user_id'),
        mysql_engine='InnoDB',
        mysql_charset='utf8mb4',
        mysql_collate='utf8mb4_0900_ai_ci',
    )
    op.create_index('ix_job_assignments_service_job_id', 'job_assignments', ['service_job_id'])
    op.create_index('ix_job_assignments_user_id', 'job_assignments', ['user_id'])
    op.create_table(
        'job_stage_history',
        sa.Column('id', mysql.BIGINT(unsigned=True), primary_key=True, autoincrement=True, nullable=False),
        sa.Column('service_job_id', mysql.BIGINT(unsigned=True), nullable=False),
        sa.Column('from_status', sa.String(30), nullable=True),
        sa.Column('to_status', sa.String(30), nullable=False),
        sa.Column('changed_by', mysql.BIGINT(unsigned=True), nullable=False),
        sa.Column('notes', sa.String(500), nullable=True),
        sa.Column('changed_at', mysql.DATETIME(fsp=6), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP(6)")),
        sa.ForeignKeyConstraint(['service_job_id'], ["service_jobs.id"], name='fk_job_stage_history_service_job_id'),
        sa.ForeignKeyConstraint(['changed_by'], ["users.id"], name='fk_job_stage_history_changed_by'),
        mysql_engine='InnoDB',
        mysql_charset='utf8mb4',
        mysql_collate='utf8mb4_0900_ai_ci',
    )
    op.create_index('ix_job_stage_history_service_job_id', 'job_stage_history', ['service_job_id'])
    op.create_index('ix_job_stage_history_changed_by', 'job_stage_history', ['changed_by'])
    op.create_table(
        'quality_checks',
        sa.Column('id', mysql.BIGINT(unsigned=True), primary_key=True, autoincrement=True, nullable=False),
        sa.Column('carpet_item_id', mysql.BIGINT(unsigned=True), nullable=True),
        sa.Column('service_job_id', mysql.BIGINT(unsigned=True), nullable=True),
        sa.Column('result', sa.String(30), nullable=False),
        sa.Column('notes', sa.Text(), nullable=True),
        sa.Column('inspected_by', mysql.BIGINT(unsigned=True), nullable=False),
        sa.Column('inspected_at', mysql.DATETIME(fsp=6), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP(6)")),
        sa.ForeignKeyConstraint(['carpet_item_id'], ["carpet_items.id"], name='fk_quality_checks_carpet_item_id'),
        sa.ForeignKeyConstraint(['service_job_id'], ["service_jobs.id"], name='fk_quality_checks_service_job_id'),
        sa.ForeignKeyConstraint(['inspected_by'], ["users.id"], name='fk_quality_checks_inspected_by'),
        sa.CheckConstraint('(carpet_item_id IS NULL) <> (service_job_id IS NULL)', name='ck_quality_checks_subject'),
        mysql_engine='InnoDB',
        mysql_charset='utf8mb4',
        mysql_collate='utf8mb4_0900_ai_ci',
    )
    op.create_index('ix_quality_checks_carpet_item_id', 'quality_checks', ['carpet_item_id'])
    op.create_index('ix_quality_checks_service_job_id', 'quality_checks', ['service_job_id'])
    op.create_index('ix_quality_checks_inspected_by', 'quality_checks', ['inspected_by'])


def downgrade() -> None:
    op.drop_table('quality_checks')
    op.drop_table('job_stage_history')
    op.drop_table('job_assignments')
    op.drop_table('service_job_lines')
    op.drop_table('bay_slot_claims')
    op.drop_table('service_jobs')
    op.drop_table('booking_services')
    op.drop_table('booking_status_history')
    op.drop_table('car_wash_bookings')
    op.drop_table('wash_bays')
    op.drop_table('business_hour_exceptions')
    op.drop_table('business_hours')
    op.drop_table('vehicle_ownerships')
    op.drop_table('vehicles')
