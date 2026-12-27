"""ORM models: carwash domain."""
from __future__ import annotations

from datetime import date, datetime, time
from decimal import Decimal
from typing import Any

import sqlalchemy as sa
from sqlalchemy.dialects import mysql
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.schema import FetchedValue

from app.db.base import Base


class Vehicle(Base):
    """Vehicle identity; owners are in vehicle_ownerships."""

    __tablename__ = "vehicles"
    __table_args__ = (
        sa.UniqueConstraint('registration_normalized', name='uq_vehicles_registration_normalized'),
        {'mysql_engine': 'InnoDB', 'mysql_charset': 'utf8mb4', 'mysql_collate': 'utf8mb4_0900_ai_ci'},
    )

    id: Mapped[int] = mapped_column(mysql.BIGINT(unsigned=True), primary_key=True, autoincrement=True, nullable=False)
    registration_no: Mapped[str] = mapped_column(sa.String(20), nullable=False)
    registration_normalized: Mapped[str] = mapped_column(sa.String(20), nullable=False)
    vehicle_type: Mapped[str] = mapped_column(sa.String(40), nullable=False)
    make: Mapped[str | None] = mapped_column(sa.String(60), nullable=True)
    model: Mapped[str | None] = mapped_column(sa.String(60), nullable=True)
    color: Mapped[str | None] = mapped_column(sa.String(40), nullable=True)
    notes: Mapped[str | None] = mapped_column(sa.Text(), nullable=True)
    created_at: Mapped[datetime] = mapped_column(mysql.DATETIME(fsp=6), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP(6)"))
    updated_at: Mapped[datetime] = mapped_column(mysql.DATETIME(fsp=6), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6)"), server_onupdate=FetchedValue())


class VehicleOwnership(Base):
    """Ownership history."""

    __tablename__ = "vehicle_ownerships"
    __table_args__ = (
        sa.UniqueConstraint('current_vehicle_id', name='uq_vehicle_ownerships_current_vehicle_id'),
        sa.ForeignKeyConstraint(['vehicle_id'], ["vehicles.id"], name='fk_vehicle_ownerships_vehicle_id'),
        sa.ForeignKeyConstraint(['customer_id'], ["customers.id"], name='fk_vehicle_ownerships_customer_id'),
        sa.ForeignKeyConstraint(['recorded_by'], ["users.id"], name='fk_vehicle_ownerships_recorded_by'),
        sa.CheckConstraint('ended_at IS NULL OR ended_at >= started_at', name='ck_vehicle_ownerships_period'),
        sa.Index('ix_vehicle_ownerships_vehicle_id', 'vehicle_id'),
        sa.Index('ix_vehicle_ownerships_customer_id', 'customer_id'),
        sa.Index('ix_vehicle_ownerships_recorded_by', 'recorded_by'),
        {'mysql_engine': 'InnoDB', 'mysql_charset': 'utf8mb4', 'mysql_collate': 'utf8mb4_0900_ai_ci'},
    )

    id: Mapped[int] = mapped_column(mysql.BIGINT(unsigned=True), primary_key=True, autoincrement=True, nullable=False)
    vehicle_id: Mapped[int] = mapped_column(mysql.BIGINT(unsigned=True), nullable=False)
    customer_id: Mapped[int] = mapped_column(mysql.BIGINT(unsigned=True), nullable=False)
    started_at: Mapped[datetime] = mapped_column(mysql.DATETIME(fsp=6), nullable=False)
    ended_at: Mapped[datetime | None] = mapped_column(mysql.DATETIME(fsp=6), nullable=True)
    recorded_by: Mapped[int] = mapped_column(mysql.BIGINT(unsigned=True), nullable=False)
    change_reason: Mapped[str | None] = mapped_column(sa.String(500), nullable=True)
    current_vehicle_id: Mapped[int | None] = mapped_column(mysql.BIGINT(unsigned=True), sa.Computed('CASE WHEN ended_at IS NULL THEN vehicle_id END', persisted=True), nullable=True)


class BusinessHour(Base):
    """Weekly local hours (ISO day 1=Monday)."""

    __tablename__ = "business_hours"
    __table_args__ = (
        sa.UniqueConstraint('day_of_week', 'effective_from', 'opens_at', name='uq_business_hours_day_of_week_effective_from_opens_at'),
        sa.CheckConstraint('day_of_week BETWEEN 1 AND 7', name='ck_business_hours_day'),
        sa.CheckConstraint('closes_at > opens_at', name='ck_business_hours_hours'),
        sa.CheckConstraint('effective_to IS NULL OR effective_to >= effective_from', name='ck_business_hours_period'),
        {'mysql_engine': 'InnoDB', 'mysql_charset': 'utf8mb4', 'mysql_collate': 'utf8mb4_0900_ai_ci'},
    )

    id: Mapped[int] = mapped_column(mysql.BIGINT(unsigned=True), primary_key=True, autoincrement=True, nullable=False)
    day_of_week: Mapped[int] = mapped_column(sa.Integer(), nullable=False)
    opens_at: Mapped[time] = mapped_column(sa.Time(), nullable=False)
    closes_at: Mapped[time] = mapped_column(sa.Time(), nullable=False)
    effective_from: Mapped[date] = mapped_column(sa.Date(), nullable=False)
    effective_to: Mapped[date | None] = mapped_column(sa.Date(), nullable=True)


class BusinessHourException(Base):
    """Closures and special hours."""

    __tablename__ = "business_hour_exceptions"
    __table_args__ = (
        sa.UniqueConstraint('exception_date', name='uq_business_hour_exceptions_exception_date'),
        sa.CheckConstraint('is_closed = 1 OR (opens_at IS NOT NULL AND closes_at IS NOT NULL AND closes_at > opens_at)', name='ck_business_hour_exceptions_hours'),
        {'mysql_engine': 'InnoDB', 'mysql_charset': 'utf8mb4', 'mysql_collate': 'utf8mb4_0900_ai_ci'},
    )

    id: Mapped[int] = mapped_column(mysql.BIGINT(unsigned=True), primary_key=True, autoincrement=True, nullable=False)
    exception_date: Mapped[date] = mapped_column(sa.Date(), nullable=False)
    is_closed: Mapped[bool] = mapped_column(sa.Boolean(), nullable=False, server_default=sa.text('0'))
    opens_at: Mapped[time | None] = mapped_column(sa.Time(), nullable=True)
    closes_at: Mapped[time | None] = mapped_column(sa.Time(), nullable=True)
    reason: Mapped[str | None] = mapped_column(sa.String(255), nullable=True)


class WashBay(Base):
    """Physical wash bays."""

    __tablename__ = "wash_bays"
    __table_args__ = (
        sa.UniqueConstraint('bay_code', name='uq_wash_bays_bay_code'),
        {'mysql_engine': 'InnoDB', 'mysql_charset': 'utf8mb4', 'mysql_collate': 'utf8mb4_0900_ai_ci'},
    )

    id: Mapped[int] = mapped_column(mysql.BIGINT(unsigned=True), primary_key=True, autoincrement=True, nullable=False)
    bay_code: Mapped[str] = mapped_column(sa.String(30), nullable=False)
    name: Mapped[str] = mapped_column(sa.String(100), nullable=False)
    is_active: Mapped[bool] = mapped_column(sa.Boolean(), nullable=False, server_default=sa.text('1'))


class CarWashBooking(Base):
    """Bookings."""

    __tablename__ = "car_wash_bookings"
    __table_args__ = (
        sa.UniqueConstraint('booking_ref', name='uq_car_wash_bookings_booking_ref'),
        sa.ForeignKeyConstraint(['customer_id'], ["customers.id"], name='fk_car_wash_bookings_customer_id'),
        sa.ForeignKeyConstraint(['vehicle_id'], ["vehicles.id"], name='fk_car_wash_bookings_vehicle_id'),
        sa.ForeignKeyConstraint(['approved_by'], ["users.id"], name='fk_car_wash_bookings_approved_by'),
        sa.CheckConstraint('preferred_end > preferred_start', name='ck_car_wash_bookings_period'),
        sa.Index('ix_car_wash_bookings_preferred_start_status', 'preferred_start', 'status'),
        sa.Index('ix_car_wash_bookings_customer_id', 'customer_id'),
        sa.Index('ix_car_wash_bookings_vehicle_id', 'vehicle_id'),
        sa.Index('ix_car_wash_bookings_approved_by', 'approved_by'),
        {'mysql_engine': 'InnoDB', 'mysql_charset': 'utf8mb4', 'mysql_collate': 'utf8mb4_0900_ai_ci'},
    )

    id: Mapped[int] = mapped_column(mysql.BIGINT(unsigned=True), primary_key=True, autoincrement=True, nullable=False)
    booking_ref: Mapped[str] = mapped_column(sa.String(40), nullable=False)
    customer_id: Mapped[int] = mapped_column(mysql.BIGINT(unsigned=True), nullable=False)
    vehicle_id: Mapped[int] = mapped_column(mysql.BIGINT(unsigned=True), nullable=False)
    preferred_start: Mapped[datetime] = mapped_column(mysql.DATETIME(fsp=6), nullable=False)
    preferred_end: Mapped[datetime] = mapped_column(mysql.DATETIME(fsp=6), nullable=False)
    status: Mapped[str] = mapped_column(sa.String(30), nullable=False)
    source_code: Mapped[str] = mapped_column(sa.String(30), nullable=False)
    customer_instructions: Mapped[str | None] = mapped_column(sa.Text(), nullable=True)
    approved_by: Mapped[int | None] = mapped_column(mysql.BIGINT(unsigned=True), nullable=True)
    approved_at: Mapped[datetime | None] = mapped_column(mysql.DATETIME(fsp=6), nullable=True)
    version_no: Mapped[int] = mapped_column(sa.Integer(), nullable=False, server_default=sa.text("1"))
    created_at: Mapped[datetime] = mapped_column(mysql.DATETIME(fsp=6), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP(6)"))
    services: Mapped[list["BookingService"]] = relationship(back_populates="booking", foreign_keys="BookingService.booking_id", lazy="raise")

    __mapper_args__ = {"version_id_col": version_no}


class BookingStatusHistory(Base):
    """Append-only booking history."""

    __tablename__ = "booking_status_history"
    __table_args__ = (
        sa.ForeignKeyConstraint(['booking_id'], ["car_wash_bookings.id"], name='fk_booking_status_history_booking_id'),
        sa.ForeignKeyConstraint(['changed_by'], ["users.id"], name='fk_booking_status_history_changed_by'),
        sa.Index('ix_booking_status_history_booking_id', 'booking_id'),
        sa.Index('ix_booking_status_history_changed_by', 'changed_by'),
        {'mysql_engine': 'InnoDB', 'mysql_charset': 'utf8mb4', 'mysql_collate': 'utf8mb4_0900_ai_ci'},
    )

    id: Mapped[int] = mapped_column(mysql.BIGINT(unsigned=True), primary_key=True, autoincrement=True, nullable=False)
    booking_id: Mapped[int] = mapped_column(mysql.BIGINT(unsigned=True), nullable=False)
    from_status: Mapped[str | None] = mapped_column(sa.String(30), nullable=True)
    to_status: Mapped[str] = mapped_column(sa.String(30), nullable=False)
    changed_by: Mapped[int | None] = mapped_column(mysql.BIGINT(unsigned=True), nullable=True)
    notes: Mapped[str | None] = mapped_column(sa.String(500), nullable=True)
    changed_at: Mapped[datetime] = mapped_column(mysql.DATETIME(fsp=6), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP(6)"))


class BookingService(Base):
    """Requested services with snapshots."""

    __tablename__ = "booking_services"
    __table_args__ = (
        sa.ForeignKeyConstraint(['booking_id'], ["car_wash_bookings.id"], name='fk_booking_services_booking_id'),
        sa.ForeignKeyConstraint(['service_id'], ["services.id"], name='fk_booking_services_service_id'),
        sa.CheckConstraint('quantity > 0 AND unit_price_snapshot >= 0 AND duration_minutes_snapshot > 0 AND line_total >= 0', name='ck_booking_services_values'),
        sa.Index('ix_booking_services_booking_id', 'booking_id'),
        sa.Index('ix_booking_services_service_id', 'service_id'),
        {'mysql_engine': 'InnoDB', 'mysql_charset': 'utf8mb4', 'mysql_collate': 'utf8mb4_0900_ai_ci'},
    )

    id: Mapped[int] = mapped_column(mysql.BIGINT(unsigned=True), primary_key=True, autoincrement=True, nullable=False)
    booking_id: Mapped[int] = mapped_column(mysql.BIGINT(unsigned=True), nullable=False)
    service_id: Mapped[int] = mapped_column(mysql.BIGINT(unsigned=True), nullable=False)
    service_name_snapshot: Mapped[str] = mapped_column(sa.String(150), nullable=False)
    quantity: Mapped[Decimal] = mapped_column(sa.Numeric(8, 2), nullable=False)
    unit_price_snapshot: Mapped[Decimal] = mapped_column(sa.Numeric(12, 2), nullable=False)
    duration_minutes_snapshot: Mapped[int] = mapped_column(sa.Integer(), nullable=False)
    line_total: Mapped[Decimal] = mapped_column(sa.Numeric(12, 2), nullable=False)
    booking: Mapped["CarWashBooking"] = relationship(back_populates="services", foreign_keys=[booking_id], lazy="raise")


class ServiceJob(Base):
    """Car-wash job (booking or walk-in)."""

    __tablename__ = "service_jobs"
    __table_args__ = (
        sa.UniqueConstraint('job_ref', name='uq_service_jobs_job_ref'),
        sa.UniqueConstraint('booking_id', name='uq_service_jobs_booking_id'),
        sa.ForeignKeyConstraint(['booking_id'], ["car_wash_bookings.id"], name='fk_service_jobs_booking_id'),
        sa.ForeignKeyConstraint(['customer_id'], ["customers.id"], name='fk_service_jobs_customer_id'),
        sa.ForeignKeyConstraint(['vehicle_id'], ["vehicles.id"], name='fk_service_jobs_vehicle_id'),
        sa.ForeignKeyConstraint(['created_by'], ["users.id"], name='fk_service_jobs_created_by'),
        sa.Index('ix_service_jobs_job_status_checked_in_at', 'job_status', 'checked_in_at'),
        sa.Index('ix_service_jobs_customer_id', 'customer_id'),
        sa.Index('ix_service_jobs_vehicle_id', 'vehicle_id'),
        sa.Index('ix_service_jobs_created_by', 'created_by'),
        {'mysql_engine': 'InnoDB', 'mysql_charset': 'utf8mb4', 'mysql_collate': 'utf8mb4_0900_ai_ci'},
    )

    id: Mapped[int] = mapped_column(mysql.BIGINT(unsigned=True), primary_key=True, autoincrement=True, nullable=False)
    job_ref: Mapped[str] = mapped_column(sa.String(40), nullable=False)
    booking_id: Mapped[int | None] = mapped_column(mysql.BIGINT(unsigned=True), nullable=True)
    customer_id: Mapped[int] = mapped_column(mysql.BIGINT(unsigned=True), nullable=False)
    vehicle_id: Mapped[int] = mapped_column(mysql.BIGINT(unsigned=True), nullable=False)
    job_status: Mapped[str] = mapped_column(sa.String(30), nullable=False)
    checked_in_at: Mapped[datetime] = mapped_column(mysql.DATETIME(fsp=6), nullable=False)
    started_at: Mapped[datetime | None] = mapped_column(mysql.DATETIME(fsp=6), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(mysql.DATETIME(fsp=6), nullable=True)
    handed_over_at: Mapped[datetime | None] = mapped_column(mysql.DATETIME(fsp=6), nullable=True)
    created_by: Mapped[int] = mapped_column(mysql.BIGINT(unsigned=True), nullable=False)
    version_no: Mapped[int] = mapped_column(sa.Integer(), nullable=False, server_default=sa.text("1"))
    lines: Mapped[list["ServiceJobLine"]] = relationship(back_populates="job", foreign_keys="ServiceJobLine.service_job_id", lazy="raise")

    __mapper_args__ = {"version_id_col": version_no}


class BaySlotClaim(Base):
    """One row per bay per booked time slot."""

    __tablename__ = "bay_slot_claims"
    __table_args__ = (
        sa.UniqueConstraint('bay_id', 'slot_start', 'active_flag', name='uq_bay_slot_claims_bay_id_slot_start_active_flag'),
        sa.ForeignKeyConstraint(['bay_id'], ["wash_bays.id"], name='fk_bay_slot_claims_bay_id'),
        sa.ForeignKeyConstraint(['booking_id'], ["car_wash_bookings.id"], name='fk_bay_slot_claims_booking_id'),
        sa.ForeignKeyConstraint(['service_job_id'], ["service_jobs.id"], name='fk_bay_slot_claims_service_job_id'),
        sa.CheckConstraint('slot_end > slot_start', name='ck_bay_slot_claims_period'),
        sa.CheckConstraint('(booking_id IS NULL) <> (service_job_id IS NULL)', name='ck_bay_slot_claims_subject'),
        sa.Index('ix_bay_slot_claims_booking_id', 'booking_id'),
        sa.Index('ix_bay_slot_claims_service_job_id', 'service_job_id'),
        {'mysql_engine': 'InnoDB', 'mysql_charset': 'utf8mb4', 'mysql_collate': 'utf8mb4_0900_ai_ci'},
    )

    id: Mapped[int] = mapped_column(mysql.BIGINT(unsigned=True), primary_key=True, autoincrement=True, nullable=False)
    bay_id: Mapped[int] = mapped_column(mysql.BIGINT(unsigned=True), nullable=False)
    slot_start: Mapped[datetime] = mapped_column(mysql.DATETIME(fsp=6), nullable=False)
    slot_end: Mapped[datetime] = mapped_column(mysql.DATETIME(fsp=6), nullable=False)
    booking_id: Mapped[int | None] = mapped_column(mysql.BIGINT(unsigned=True), nullable=True)
    service_job_id: Mapped[int | None] = mapped_column(mysql.BIGINT(unsigned=True), nullable=True)
    claimed_at: Mapped[datetime] = mapped_column(mysql.DATETIME(fsp=6), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP(6)"))
    released_at: Mapped[datetime | None] = mapped_column(mysql.DATETIME(fsp=6), nullable=True)
    active_flag: Mapped[int | None] = mapped_column(sa.Integer(), sa.Computed('CASE WHEN released_at IS NULL THEN 1 END', persisted=True), nullable=True)


class ServiceJobLine(Base):
    """Services performed."""

    __tablename__ = "service_job_lines"
    __table_args__ = (
        sa.ForeignKeyConstraint(['service_job_id'], ["service_jobs.id"], name='fk_service_job_lines_service_job_id'),
        sa.ForeignKeyConstraint(['service_id'], ["services.id"], name='fk_service_job_lines_service_id'),
        sa.CheckConstraint('quantity > 0 AND unit_price_snapshot >= 0 AND line_total >= 0', name='ck_service_job_lines_values'),
        sa.Index('ix_service_job_lines_service_job_id', 'service_job_id'),
        sa.Index('ix_service_job_lines_service_id', 'service_id'),
        {'mysql_engine': 'InnoDB', 'mysql_charset': 'utf8mb4', 'mysql_collate': 'utf8mb4_0900_ai_ci'},
    )

    id: Mapped[int] = mapped_column(mysql.BIGINT(unsigned=True), primary_key=True, autoincrement=True, nullable=False)
    service_job_id: Mapped[int] = mapped_column(mysql.BIGINT(unsigned=True), nullable=False)
    service_id: Mapped[int | None] = mapped_column(mysql.BIGINT(unsigned=True), nullable=True)
    description_snapshot: Mapped[str] = mapped_column(sa.String(255), nullable=False)
    quantity: Mapped[Decimal] = mapped_column(sa.Numeric(8, 2), nullable=False)
    unit_price_snapshot: Mapped[Decimal] = mapped_column(sa.Numeric(12, 2), nullable=False)
    line_total: Mapped[Decimal] = mapped_column(sa.Numeric(12, 2), nullable=False)
    added_at: Mapped[datetime] = mapped_column(mysql.DATETIME(fsp=6), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP(6)"))
    job: Mapped["ServiceJob"] = relationship(back_populates="lines", foreign_keys=[service_job_id], lazy="raise")


class JobAssignment(Base):
    """Staff assignments."""

    __tablename__ = "job_assignments"
    __table_args__ = (
        sa.ForeignKeyConstraint(['service_job_id'], ["service_jobs.id"], name='fk_job_assignments_service_job_id'),
        sa.ForeignKeyConstraint(['user_id'], ["users.id"], name='fk_job_assignments_user_id'),
        sa.Index('ix_job_assignments_service_job_id', 'service_job_id'),
        sa.Index('ix_job_assignments_user_id', 'user_id'),
        {'mysql_engine': 'InnoDB', 'mysql_charset': 'utf8mb4', 'mysql_collate': 'utf8mb4_0900_ai_ci'},
    )

    id: Mapped[int] = mapped_column(mysql.BIGINT(unsigned=True), primary_key=True, autoincrement=True, nullable=False)
    service_job_id: Mapped[int] = mapped_column(mysql.BIGINT(unsigned=True), nullable=False)
    user_id: Mapped[int] = mapped_column(mysql.BIGINT(unsigned=True), nullable=False)
    assignment_role: Mapped[str] = mapped_column(sa.String(30), nullable=False)
    assigned_at: Mapped[datetime] = mapped_column(mysql.DATETIME(fsp=6), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP(6)"))
    ended_at: Mapped[datetime | None] = mapped_column(mysql.DATETIME(fsp=6), nullable=True)


class JobStageHistory(Base):
    """Append-only job progress."""

    __tablename__ = "job_stage_history"
    __table_args__ = (
        sa.ForeignKeyConstraint(['service_job_id'], ["service_jobs.id"], name='fk_job_stage_history_service_job_id'),
        sa.ForeignKeyConstraint(['changed_by'], ["users.id"], name='fk_job_stage_history_changed_by'),
        sa.Index('ix_job_stage_history_service_job_id', 'service_job_id'),
        sa.Index('ix_job_stage_history_changed_by', 'changed_by'),
        {'mysql_engine': 'InnoDB', 'mysql_charset': 'utf8mb4', 'mysql_collate': 'utf8mb4_0900_ai_ci'},
    )

    id: Mapped[int] = mapped_column(mysql.BIGINT(unsigned=True), primary_key=True, autoincrement=True, nullable=False)
    service_job_id: Mapped[int] = mapped_column(mysql.BIGINT(unsigned=True), nullable=False)
    from_status: Mapped[str | None] = mapped_column(sa.String(30), nullable=True)
    to_status: Mapped[str] = mapped_column(sa.String(30), nullable=False)
    changed_by: Mapped[int] = mapped_column(mysql.BIGINT(unsigned=True), nullable=False)
    notes: Mapped[str | None] = mapped_column(sa.String(500), nullable=True)
    changed_at: Mapped[datetime] = mapped_column(mysql.DATETIME(fsp=6), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP(6)"))


class QualityCheck(Base):
    """Inspection of one carpet or one job."""

    __tablename__ = "quality_checks"
    __table_args__ = (
        sa.ForeignKeyConstraint(['carpet_item_id'], ["carpet_items.id"], name='fk_quality_checks_carpet_item_id'),
        sa.ForeignKeyConstraint(['service_job_id'], ["service_jobs.id"], name='fk_quality_checks_service_job_id'),
        sa.ForeignKeyConstraint(['inspected_by'], ["users.id"], name='fk_quality_checks_inspected_by'),
        sa.CheckConstraint('(carpet_item_id IS NULL) <> (service_job_id IS NULL)', name='ck_quality_checks_subject'),
        sa.Index('ix_quality_checks_carpet_item_id', 'carpet_item_id'),
        sa.Index('ix_quality_checks_service_job_id', 'service_job_id'),
        sa.Index('ix_quality_checks_inspected_by', 'inspected_by'),
        {'mysql_engine': 'InnoDB', 'mysql_charset': 'utf8mb4', 'mysql_collate': 'utf8mb4_0900_ai_ci'},
    )

    id: Mapped[int] = mapped_column(mysql.BIGINT(unsigned=True), primary_key=True, autoincrement=True, nullable=False)
    carpet_item_id: Mapped[int | None] = mapped_column(mysql.BIGINT(unsigned=True), nullable=True)
    service_job_id: Mapped[int | None] = mapped_column(mysql.BIGINT(unsigned=True), nullable=True)
    result: Mapped[str] = mapped_column(sa.String(30), nullable=False)
    notes: Mapped[str | None] = mapped_column(sa.Text(), nullable=True)
    inspected_by: Mapped[int] = mapped_column(mysql.BIGINT(unsigned=True), nullable=False)
    inspected_at: Mapped[datetime] = mapped_column(mysql.DATETIME(fsp=6), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP(6)"))
