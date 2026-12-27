"""Vehicles, bookings and service jobs."""
from datetime import date, datetime, timedelta
from decimal import Decimal

from fastapi import Depends
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.common import (fetch, get_db, module, naive_utc, page, require, router, row, rows)
from app.db.session import utcnow
from app.models import (BookingService, BookingStatusHistory, CarWashBooking, Customer,
                        JobAssignment, JobStageHistory, QualityCheck, ServiceJob,
                        ServiceJobLine, User, Vehicle, VehicleOwnership, BaySlotClaim, WashBay)
from app.services import carwash, vehicles

vehicles_api = router("/vehicles", "car wash", module("CAR_WASH"))
bookings = router("/car-wash-bookings", "car wash", module("CAR_WASH"))
jobs = router("/service-jobs", "car wash", module("CAR_WASH"))
staff = require("booking.manage")


class VehicleIn(BaseModel):
    registration_no: str = Field(max_length=20)
    vehicle_type: str = Field(max_length=40)
    customer_id: int
    make: str | None = Field(None, max_length=60)
    model: str | None = Field(None, max_length=60)
    color: str | None = Field(None, max_length=40)


class Transfer(BaseModel):
    customer_id: int
    reason: str = Field(min_length=3, max_length=500)


class Selection(BaseModel):
    service_id: int
    quantity: Decimal = Field(Decimal(1), gt=0, max_digits=8, decimal_places=2)


class BookingIn(BaseModel):
    customer_id: int
    vehicle_id: int
    start: datetime
    services: list[Selection] = Field(min_length=1, max_length=20)
    instructions: str | None = Field(None, max_length=2000)


class Decision(BaseModel):
    decision: str = Field(pattern="^(APPROVE|REJECT|RESCHEDULE|CANCEL|NO_SHOW)$")
    notes: str | None = Field(None, max_length=500)
    new_start: datetime | None = None


class WalkIn(BaseModel):
    customer_id: int
    vehicle_id: int
    services: list[Selection] = Field(min_length=1, max_length=20)
    bay_id: int | None = None
    start: datetime | None = None


class AddOn(Selection):
    customer_approval: str = Field(min_length=3, max_length=500)


class Move(BaseModel):
    status: str = Field(pattern="^(IN_PROGRESS|INSPECTION|HANDED_OVER|CANCELLED)$")
    notes: str | None = Field(None, max_length=500)
    override_reason: str | None = Field(None, max_length=500)


class Check(BaseModel):
    result: str = Field(pattern="^(PASS|FAIL)$")
    notes: str | None = None


class Assign(BaseModel):
    user_id: int
    role: str = Field("OPERATOR", max_length=30)


def _picked(items: list[Selection]) -> list[tuple[int, Decimal]]:
    return [(s.service_id, s.quantity) for s in items]


@vehicles_api.get("")
def find(registration: str = "", page_no: int = 1, db: Session = Depends(get_db),
         _: User = Depends(staff)):
    query = select(Vehicle).order_by(Vehicle.registration_normalized)
    if registration:
        query = query.where(Vehicle.registration_normalized.startswith(
            vehicles.normalize_registration(registration), autoescape=True))
    return page(db, query, page_no)


@vehicles_api.post("", status_code=201)
def register(body: VehicleIn, db: Session = Depends(get_db), actor: User = Depends(staff)):
    fetch(db, Customer, body.customer_id)
    vehicle = vehicles.register_vehicle(db, body.registration_no, body.vehicle_type,
                                        body.customer_id, actor.id)
    vehicle.make, vehicle.model, vehicle.color = body.make, body.model, body.color
    db.flush()
    db.refresh(vehicle)
    return row(vehicle)


@vehicles_api.get("/{vehicle_id}")
def vehicle_detail(vehicle_id: int, db: Session = Depends(get_db), _: User = Depends(staff)):
    found = fetch(db, Vehicle, vehicle_id)
    child = lambda m: rows(db.scalars(select(m).where(m.vehicle_id == vehicle_id).order_by(m.id)))
    return {**row(found), "owners": child(VehicleOwnership), "jobs": child(ServiceJob)}


@vehicles_api.post("/{vehicle_id}/transfer", status_code=201)
def transfer(vehicle_id: int, body: Transfer, db: Session = Depends(get_db),
             actor: User = Depends(staff)):
    fetch(db, Vehicle, vehicle_id)
    fetch(db, Customer, body.customer_id)
    return row(vehicles.transfer_ownership(db, vehicle_id, body.customer_id, actor.id,
                                           body.reason))


@bookings.get("")
def list_bookings(status: str | None = None, on: date | None = None, page_no: int = 1,
                  db: Session = Depends(get_db), _: User = Depends(staff)):
    query = select(CarWashBooking).order_by(CarWashBooking.preferred_start)
    if status:
        query = query.where(CarWashBooking.status == status)
    if on:
        start = datetime.combine(on, datetime.min.time())
        query = query.where(CarWashBooking.preferred_start >= start - timedelta(hours=14),
                            CarWashBooking.preferred_start < start + timedelta(hours=38))
    return page(db, query, page_no)


@bookings.get("/bay-usage")
def bay_usage(start: datetime, end: datetime, db: Session = Depends(get_db),
              _: User = Depends(staff)):
    taken = db.scalars(select(BaySlotClaim).where(
        BaySlotClaim.released_at.is_(None), BaySlotClaim.slot_start < naive_utc(end),
        BaySlotClaim.slot_end > naive_utc(start)).order_by(BaySlotClaim.slot_start))
    return {"bays": rows(db.scalars(select(WashBay).where(WashBay.is_active.is_(True)))),
            "claims": rows(taken)}


@bookings.post("", status_code=201)
def create(body: BookingIn, db: Session = Depends(get_db), actor: User = Depends(staff)):
    fetch(db, Customer, body.customer_id)
    return row(carwash.create_booking(
        db, body.customer_id, body.vehicle_id, naive_utc(body.start), _picked(body.services),
        "STAFF", actor.id, body.instructions))


@bookings.get("/{booking_id}")
def booking_detail(booking_id: int, db: Session = Depends(get_db), _: User = Depends(staff)):
    found = fetch(db, CarWashBooking, booking_id)
    child = lambda m: rows(db.scalars(select(m).where(m.booking_id == booking_id).order_by(m.id)))
    return {**row(found), "services": child(BookingService),
            "history": child(BookingStatusHistory)}


@bookings.post("/{booking_id}/decision")
def decide(booking_id: int, body: Decision, db: Session = Depends(get_db),
           actor: User = Depends(staff)):
    fetch(db, CarWashBooking, booking_id)
    return row(carwash.decide_booking(db, booking_id, body.decision, actor.id, body.notes,
                                      naive_utc(body.new_start)))


@bookings.post("/{booking_id}/check-in", status_code=201)
def check_in(booking_id: int, db: Session = Depends(get_db), actor: User = Depends(staff)):
    fetch(db, CarWashBooking, booking_id)
    return row(carwash.check_in(db, booking_id, actor.id))


@jobs.get("")
def queue(status: str | None = None, page_no: int = 1, db: Session = Depends(get_db),
          _: User = Depends(staff)):
    query = select(ServiceJob).order_by(ServiceJob.checked_in_at.desc())
    if status:
        query = query.where(ServiceJob.job_status == status)
    return page(db, query, page_no)


@jobs.post("", status_code=201)
def walk_in(body: WalkIn, db: Session = Depends(get_db), actor: User = Depends(staff)):
    return row(carwash.walk_in(db, body.customer_id, body.vehicle_id, _picked(body.services),
                               actor.id, body.bay_id, naive_utc(body.start)))


@jobs.get("/{job_id}")
def job_detail(job_id: int, db: Session = Depends(get_db), _: User = Depends(staff)):
    found = fetch(db, ServiceJob, job_id)
    child = lambda m: rows(db.scalars(select(m).where(m.service_job_id == job_id).order_by(m.id)))
    return {**row(found), "lines": child(ServiceJobLine), "assignments": child(JobAssignment),
            "history": child(JobStageHistory), "checks": child(QualityCheck)}


@jobs.post("/{job_id}/lines", status_code=201)
def add_on(job_id: int, body: AddOn, db: Session = Depends(get_db), actor: User = Depends(staff)):
    fetch(db, ServiceJob, job_id)
    return row(carwash.add_line(db, job_id, body.service_id, body.quantity, actor.id,
                                body.customer_approval))


@jobs.post("/{job_id}/assignments", status_code=201)
def assign(job_id: int, body: Assign, db: Session = Depends(get_db), _: User = Depends(staff)):
    fetch(db, ServiceJob, job_id)
    fetch(db, User, body.user_id)
    for old in db.scalars(select(JobAssignment).where(
            JobAssignment.service_job_id == job_id,
            JobAssignment.assignment_role == body.role, JobAssignment.ended_at.is_(None))):
        old.ended_at = utcnow()
    created = JobAssignment(service_job_id=job_id, user_id=body.user_id,
                            assignment_role=body.role)
    db.add(created)
    db.flush()
    return row(created)


@jobs.post("/{job_id}/status")
def move(job_id: int, body: Move, db: Session = Depends(get_db), actor: User = Depends(staff)):
    fetch(db, ServiceJob, job_id)
    return row(carwash.move_job(db, job_id, body.status, actor.id, body.notes,
                                body.override_reason))


@jobs.post("/{job_id}/quality-checks", status_code=201)
def check(job_id: int, body: Check, db: Session = Depends(get_db), actor: User = Depends(staff)):
    fetch(db, ServiceJob, job_id)
    return row(carwash.inspect_job(db, job_id, body.result, actor.id, body.notes))


@jobs.post("/{job_id}/invoice", status_code=201)
def invoice(job_id: int, db: Session = Depends(get_db),
            actor: User = Depends(require("invoice.issue"))):
    fetch(db, ServiceJob, job_id)
    return row(carwash.invoice_job(db, job_id, actor.id))
