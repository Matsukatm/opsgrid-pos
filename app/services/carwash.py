"""Bookings, walk-ins, service jobs, invoicing and handover."""
from datetime import datetime, timedelta
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.session import utcnow
from app.models import (BaySlotClaim, BookingService, BookingStatusHistory, CarWashBooking,
                        Invoice, InvoiceLine, InvoiceSource, JobStageHistory, QualityCheck,
                        Service, ServiceJob, ServiceJobLine, Vehicle, VehicleOwnership, WashBay)
from app.services import bays, notifications, settings
from app.services.billing import invoice_balance, issue_invoice
from app.services.common import (ZERO, DomainError, atomic, audit, business_profile,
                                 has_permission, lock, money)
from app.services.numbering import next_number
from app.services.pricing import header_totals, line_amounts, price_for, tax_rate_for

JOB_TRANSITIONS = {"QUEUED": ("IN_PROGRESS", "CANCELLED"), "IN_PROGRESS": ("INSPECTION", "CANCELLED"),
                   "INSPECTION": ("COMPLETED", "IN_PROGRESS"), "COMPLETED": ("HANDED_OVER",)}


def quote_services(session: Session, selections: list[tuple[int, Decimal]]) -> list[dict]:
    if not selections:
        raise DomainError("Select at least one service")
    rows = []
    for service_id, quantity in selections:
        service = session.get(Service, service_id)
        if service is None or not service.is_active or service.module_code != "CAR_WASH":
            raise DomainError("Not an active car-wash service")
        price = price_for(session, service_id)
        if price.amount is None or not service.default_duration_minutes:
            raise DomainError(f"{service.name} needs a fixed price and a duration")
        if quantity <= 0 or quantity != quantity.quantize(Decimal("0.01")):
            raise DomainError("Quantity must be positive with at most two decimals")
        rows.append({"service_id": service_id, "name": service.name, "quantity": quantity,
                     "unit": price.amount, "minutes": service.default_duration_minutes,
                     "total": money(quantity * price.amount)})
    return rows


def duration_for(session: Session, rows: list[dict]) -> timedelta:
    slot = settings.get(session, "booking.slot_minutes")
    minutes = sum(Decimal(r["minutes"]) * r["quantity"] for r in rows)
    return timedelta(minutes=slot * int(-(-minutes // slot)))


def reserve_any(session: Session, start: datetime, end: datetime, **subject) -> int:
    errors = []
    for bay in session.scalars(select(WashBay).where(WashBay.is_active.is_(True))
                               .order_by(WashBay.id)).all():
        try:
            bays.reserve(session, bay.id, start, end, **subject)
            return bay.id
        except DomainError as exc:
            errors.append(str(exc))
    raise DomainError(errors[-1] if errors else "No active wash bay")


def set_booking_status(session: Session, booking: CarWashBooking, status: str,
                       actor_id: int | None, notes: str | None = None) -> None:
    session.add(BookingStatusHistory(booking_id=booking.id, from_status=booking.status,
                                     to_status=status, changed_by=actor_id, notes=notes))
    booking.status = status
    session.flush()


def _owns(session: Session, vehicle_id: int, customer_id: int) -> bool:
    return session.scalar(select(VehicleOwnership.id).where(
        VehicleOwnership.vehicle_id == vehicle_id, VehicleOwnership.customer_id == customer_id,
        VehicleOwnership.ended_at.is_(None))) is not None


@atomic
def create_booking(session: Session, customer_id: int, vehicle_id: int, start: datetime,
                   selections: list[tuple[int, Decimal]], source: str,
                   actor_id: int | None, instructions: str | None = None) -> CarWashBooking:
    if start <= utcnow():
        raise DomainError("Bookings must be in the future")
    if not _owns(session, vehicle_id, customer_id):
        raise DomainError("The vehicle is not registered to this customer")
    rows = quote_services(session, selections)
    booking = CarWashBooking(
        booking_ref=next_number(session, "BOOKING"), customer_id=customer_id,
        vehicle_id=vehicle_id, preferred_start=start,
        preferred_end=start + duration_for(session, rows), status="REQUESTED",
        source_code=source, customer_instructions=instructions)
    session.add(booking)
    session.flush()
    session.add_all([BookingService(
        booking_id=booking.id, service_id=r["service_id"], service_name_snapshot=r["name"],
        quantity=r["quantity"], unit_price_snapshot=r["unit"],
        duration_minutes_snapshot=r["minutes"], line_total=r["total"]) for r in rows])
    session.add(BookingStatusHistory(booking_id=booking.id, to_status="REQUESTED",
                                     changed_by=actor_id))
    if settings.get(session, "booking.hold_on_request"):
        reserve_any(session, booking.preferred_start, booking.preferred_end, booking_id=booking.id)
    notifications.enqueue(session, f"booking.requested:{booking.id}", "BOOKING_REQUESTED",
                          {"booking_ref": booking.booking_ref}, customer_id=customer_id)
    return booking


def _has_claim(session: Session, booking_id: int) -> bool:
    return session.scalar(select(BaySlotClaim.id).where(
        BaySlotClaim.booking_id == booking_id,
        BaySlotClaim.released_at.is_(None)).limit(1)) is not None


@atomic
def decide_booking(session: Session, booking_id: int, decision: str, actor_id: int,
                   notes: str | None = None, new_start: datetime | None = None) -> CarWashBooking:
    booking = lock(session, CarWashBooking, booking_id)
    if booking.status not in ("REQUESTED", "APPROVED"):
        raise DomainError(f"A {booking.status} booking cannot change")
    if decision == "APPROVE":
        if not _has_claim(session, booking.id):
            reserve_any(session, booking.preferred_start, booking.preferred_end,
                        booking_id=booking.id)
        booking.approved_by, booking.approved_at = actor_id, utcnow()
        status = "APPROVED"
    elif decision == "RESCHEDULE":
        if new_start is None or new_start <= utcnow():
            raise DomainError("Provide a future start time")
        length = booking.preferred_end - booking.preferred_start
        bays.release_claims(session, booking_id=booking.id)
        booking.preferred_start, booking.preferred_end = new_start, new_start + length
        reserve_any(session, new_start, new_start + length, booking_id=booking.id)
        status = booking.status
    elif decision in ("REJECT", "CANCEL", "NO_SHOW"):
        bays.release_claims(session, booking_id=booking.id)
        status = {"REJECT": "REJECTED", "CANCEL": "CANCELLED", "NO_SHOW": "NO_SHOW"}[decision]
    else:
        raise DomainError("Unknown decision")
    set_booking_status(session, booking, status, actor_id, notes)
    notifications.enqueue(
        session, f"booking:{booking.id}:{decision}:{booking.version_no}", "BOOKING_CHANGED",
        {"booking_ref": booking.booking_ref, "status": status}, customer_id=booking.customer_id)
    return booking


def _new_job(session: Session, customer_id: int, vehicle_id: int, actor_id: int,
             rows: list[dict], booking_id: int | None) -> ServiceJob:
    job = ServiceJob(job_ref=next_number(session, "JOB"), booking_id=booking_id,
                     customer_id=customer_id, vehicle_id=vehicle_id, job_status="QUEUED",
                     checked_in_at=utcnow(), created_by=actor_id)
    session.add(job)
    session.flush()
    session.add_all([ServiceJobLine(
        service_job_id=job.id, service_id=r["service_id"], description_snapshot=r["name"],
        quantity=r["quantity"], unit_price_snapshot=r["unit"], line_total=r["total"])
        for r in rows])
    session.add(JobStageHistory(service_job_id=job.id, to_status="QUEUED", changed_by=actor_id))
    session.flush()
    return job


@atomic
def check_in(session: Session, booking_id: int, actor_id: int) -> ServiceJob:
    booking = lock(session, CarWashBooking, booking_id)
    if booking.status != "APPROVED":
        raise DomainError("Only approved bookings can be checked in")
    rows = [{"service_id": s.service_id, "name": s.service_name_snapshot, "quantity": s.quantity,
             "unit": s.unit_price_snapshot, "total": s.line_total}
            for s in session.scalars(select(BookingService)
                                     .where(BookingService.booking_id == booking_id))]
    job = _new_job(session, booking.customer_id, booking.vehicle_id, actor_id, rows, booking.id)
    set_booking_status(session, booking, "CHECKED_IN", actor_id)
    return job


@atomic
def walk_in(session: Session, customer_id: int, vehicle_id: int,
            selections: list[tuple[int, Decimal]], actor_id: int,
            bay_id: int | None = None, start: datetime | None = None) -> ServiceJob:
    if not _owns(session, vehicle_id, customer_id):
        raise DomainError("The vehicle is not registered to this customer")
    rows = quote_services(session, selections)
    job = _new_job(session, customer_id, vehicle_id, actor_id, rows, None)
    if bay_id is not None:
        if start is None:
            raise DomainError("A slot start is required to reserve a bay")
        bays.reserve(session, bay_id, start, start + duration_for(session, rows),
                     service_job_id=job.id)
    return job


@atomic
def add_line(session: Session, job_id: int, service_id: int, quantity: Decimal,
             actor_id: int, customer_approval: str) -> ServiceJobLine:
    job = lock(session, ServiceJob, job_id)
    if job.job_status not in ("QUEUED", "IN_PROGRESS") or session.scalar(
            select(InvoiceSource.id).where(InvoiceSource.service_job_id == job_id)):
        raise DomainError("The job can no longer take add-ons")
    row = quote_services(session, [(service_id, quantity)])[0]
    line = ServiceJobLine(service_job_id=job_id, service_id=service_id,
                          description_snapshot=row["name"], quantity=quantity,
                          unit_price_snapshot=row["unit"], line_total=row["total"])
    session.add(line)
    session.flush()
    audit(session, actor_id, "job.addon", "service_job", job_id,
          after={"service_id": service_id, "total": str(row["total"])},
          reason=customer_approval[:500])
    return line


@atomic
def invoice_job(session: Session, job_id: int, actor_id: int) -> Invoice:
    job = lock(session, ServiceJob, job_id)
    existing = session.scalar(
        select(Invoice).join(InvoiceSource, InvoiceSource.invoice_id == Invoice.id)
        .where(InvoiceSource.service_job_id == job_id).limit(1))
    if existing:
        return existing
    if job.job_status == "CANCELLED":
        raise DomainError("Cancelled jobs are not billed")
    inclusive = settings.get(session, "billing.tax_inclusive")
    invoice = Invoice(invoice_ref=next_number(session, "INVOICE"), customer_id=job.customer_id,
                      currency_code=business_profile(session).currency_code,
                      tax_inclusive=inclusive, subtotal=ZERO, discount_total=ZERO,
                      tax_total=ZERO, total=ZERO, created_by=actor_id)
    session.add(invoice)
    session.flush()
    session.add(InvoiceSource(invoice_id=invoice.id, service_job_id=job_id))
    lines = []
    for item in session.scalars(select(ServiceJobLine)
                                .where(ServiceJobLine.service_job_id == job_id)).all():
        price = price_for(session, item.service_id, job.checked_in_at)
        line = InvoiceLine(
            invoice_id=invoice.id, line_type="SERVICE", service_id=item.service_id,
            service_job_line_id=item.id, description_snapshot=item.description_snapshot,
            unit_code="EACH",
            **line_amounts(item.quantity, item.unit_price_snapshot,
                           tax_rate_for(session, price), inclusive))
        session.add(line)
        lines.append(line)
    session.flush()
    for key, value in header_totals(lines).items():
        setattr(invoice, key, value)
    session.flush()
    return issue_invoice(session, invoice.id, actor_id)


@atomic
def move_job(session: Session, job_id: int, to_status: str, actor_id: int,
             notes: str | None = None, override_reason: str | None = None) -> ServiceJob:
    job = lock(session, ServiceJob, job_id)
    if to_status not in JOB_TRANSITIONS.get(job.job_status, ()):
        raise DomainError(f"{job.job_status} to {to_status} is not allowed")
    if to_status == "COMPLETED":
        result = session.scalar(select(QualityCheck.result)
                                .where(QualityCheck.service_job_id == job_id)
                                .order_by(QualityCheck.id.desc()).limit(1))
        if result != "PASS":
            raise DomainError("A passed quality check is required")
    if to_status == "HANDED_OVER" and settings.get(
            session, "carwash.require_payment_before_handover"):
        invoice = invoice_job(session, job_id, actor_id)
        if invoice_balance(session, invoice.id) > 0:
            if not (override_reason and override_reason.strip()
                    and has_permission(session, actor_id, "order.release_override")):
                raise DomainError("Handover blocked: outstanding balance")
            audit(session, actor_id, "job.handover_override", "service_job", job_id,
                  reason=override_reason)
    session.add(JobStageHistory(service_job_id=job.id, from_status=job.job_status,
                                to_status=to_status, changed_by=actor_id, notes=notes))
    job.job_status = to_status
    now = utcnow()
    if to_status == "IN_PROGRESS":
        job.started_at = job.started_at or now
    elif to_status == "COMPLETED":
        job.completed_at = now
        notifications.enqueue(session, f"job.ready:{job.id}", "VEHICLE_READY",
                              {"job_ref": job.job_ref,
                               "registration": session.get(Vehicle, job.vehicle_id).registration_no},
                              customer_id=job.customer_id)
    elif to_status == "HANDED_OVER":
        job.handed_over_at = now
    if to_status in ("COMPLETED", "CANCELLED"):
        bays.release_claims(session, service_job_id=job.id)
        if job.booking_id:
            bays.release_claims(session, booking_id=job.booking_id)
            booking = lock(session, CarWashBooking, job.booking_id)
            set_booking_status(session, booking, to_status, actor_id)
    session.flush()
    return job


@atomic
def inspect_job(session: Session, job_id: int, result: str, actor_id: int,
                notes: str | None) -> QualityCheck:
    job = lock(session, ServiceJob, job_id)
    if job.job_status != "INSPECTION" or result not in ("PASS", "FAIL"):
        raise DomainError("Job must be in INSPECTION and result PASS or FAIL")
    check = QualityCheck(service_job_id=job_id, result=result, notes=notes, inspected_by=actor_id)
    session.add(check)
    session.flush()
    move_job(session, job_id, "COMPLETED" if result == "PASS" else "IN_PROGRESS", actor_id, notes)
    return check
