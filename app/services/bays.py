"""Bay capacity. Locking the bay row serialises competing reservations.

Times are naive UTC. Opening windows may not cross local midnight.
"""
from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.session import utcnow
from app.models import BaySlotClaim, BusinessHour, BusinessHourException, WashBay
from app.services.common import DomainError, atomic, business_zone, lock, require_setting


def _assert_open(session: Session, start: datetime, end: datetime, slot_minutes: int) -> None:
    zone = business_zone(session)
    local_start = start.replace(tzinfo=timezone.utc).astimezone(zone)
    local_end = end.replace(tzinfo=timezone.utc).astimezone(zone)
    day = local_start.date()
    if local_end.date() != day:
        raise DomainError("A reservation may not cross local midnight")
    if (local_start.hour * 60 + local_start.minute) % slot_minutes or start.second or start.microsecond:
        raise DomainError("Start time is not aligned to the slot grid")
    special = session.scalar(select(BusinessHourException).where(
        BusinessHourException.exception_date == day))
    if special:
        windows = [] if special.is_closed else [(special.opens_at, special.closes_at)]
    else:
        windows = [(row.opens_at, row.closes_at) for row in session.scalars(
            select(BusinessHour).where(
                BusinessHour.day_of_week == day.isoweekday(),
                BusinessHour.effective_from <= day,
                (BusinessHour.effective_to.is_(None)) | (BusinessHour.effective_to >= day)))]
    if not any(opens <= local_start.time() and local_end.time() <= closes
               for opens, closes in windows):
        raise DomainError("Outside operating hours")


@atomic
def reserve(session: Session, bay_id: int, start: datetime, end: datetime, *,
            booking_id: int | None = None, service_job_id: int | None = None) -> list[BaySlotClaim]:
    if (booking_id is None) == (service_job_id is None):
        raise DomainError("Provide exactly one of booking_id or service_job_id")
    if start.tzinfo or end.tzinfo or end <= start:
        raise DomainError("Provide naive UTC times with end after start")
    minutes = require_setting(session, "booking.slot_minutes", int)
    if minutes <= 0 or minutes > 1440:
        raise DomainError("Invalid slot size")
    step = timedelta(minutes=minutes)
    if (end - start) % step:
        raise DomainError("Duration must be a whole number of slots")
    if not lock(session, WashBay, bay_id).is_active:
        raise DomainError("Bay is inactive")
    _assert_open(session, start, end, minutes)
    if session.scalar(select(BaySlotClaim.id).where(
            BaySlotClaim.bay_id == bay_id, BaySlotClaim.released_at.is_(None),
            BaySlotClaim.slot_start < end, BaySlotClaim.slot_end > start).limit(1)):
        raise DomainError("Bay is already booked for part of this period")
    claims = []
    cursor = start
    while cursor < end:
        claims.append(BaySlotClaim(bay_id=bay_id, slot_start=cursor, slot_end=cursor + step,
                                   booking_id=booking_id, service_job_id=service_job_id))
        cursor += step
    session.add_all(claims)
    session.flush()
    return claims


@atomic
def release_claims(session: Session, *, booking_id: int | None = None,
                   service_job_id: int | None = None) -> int:
    if (booking_id is None) == (service_job_id is None):
        raise DomainError("Provide exactly one of booking_id or service_job_id")
    column, value = ((BaySlotClaim.booking_id, booking_id) if booking_id is not None
                     else (BaySlotClaim.service_job_id, service_job_id))
    claims = session.scalars(select(BaySlotClaim).where(
        column == value, BaySlotClaim.released_at.is_(None)).with_for_update()).all()
    for claim in claims:
        claim.released_at = utcnow()
    session.flush()
    return len(claims)
