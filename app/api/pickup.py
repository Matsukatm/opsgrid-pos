"""Pickup requests, availability confirmation and dispatch."""
from datetime import date, datetime

from fastapi import Depends
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.common import (fetch, get_db, module, naive_utc, page, phone_e164, require, router,
                            row, rows)
from app.db.session import utcnow
from app.models import PickupDispatch, PickupRequest, PickupRequestEvent, User
from app.services import notifications, workflow
from app.services.common import DomainError, business_zone, lock
from app.services.numbering import next_number

pickups = router("/pickup-requests", "pickup", module("PICKUP_DELIVERY"))
dispatches = router("/dispatches", "pickup", module("PICKUP_DELIVERY"))
manage = require("pickup.manage")


class PickupIn(BaseModel):
    customer_name: str = Field(min_length=1, max_length=150)
    phone: str
    pickup_address: str = Field(min_length=3, max_length=2000)
    preferred_date: date
    estimated_item_count: int | None = Field(None, gt=0, le=1000)
    instructions: str | None = Field(None, max_length=2000)
    customer_id: int | None = None


class Confirm(BaseModel):
    channel: str = Field(pattern="^(PHONE|SMS|WHATSAPP|IN_PERSON)$")
    window_start: datetime
    window_end: datetime
    confirmation_ref: str | None = Field(None, max_length=100)
    notes: str | None = None


class Reschedule(BaseModel):
    preferred_date: date
    reason: str = Field(min_length=3)


class DispatchIn(BaseModel):
    assigned_user_id: int | None = None
    scheduled_start: datetime | None = None
    scheduled_end: datetime | None = None


class DispatchStatus(BaseModel):
    status: str = Field(pattern="^(EN_ROUTE|COMPLETED|FAILED|CANCELLED)$")
    failure_reason: str | None = Field(None, max_length=500)


def event(db: Session, request_id: int, kind: str, actor_id: int | None,
          notes: str | None = None, ref: str | None = None) -> None:
    db.add(PickupRequestEvent(pickup_request_id=request_id, event_type=kind,
                              actor_user_id=actor_id, notes=notes,
                              customer_confirmation_ref=ref))


def create_request(db: Session, body: PickupIn, actor_id: int | None) -> PickupRequest:
    if body.preferred_date < datetime.now(business_zone(db)).date():
        raise DomainError("Preferred date is in the past")
    request = PickupRequest(
        request_ref=next_number(db, "PICKUP"), customer_id=body.customer_id,
        customer_name_snapshot=body.customer_name, phone_snapshot=phone_e164(body.phone),
        pickup_address_text=body.pickup_address, preferred_date=body.preferred_date,
        estimated_item_count=body.estimated_item_count, instructions=body.instructions,
        status="AWAITING_CONFIRMATION")
    db.add(request)
    db.flush()
    event(db, request.id, "CREATED", actor_id)
    notifications.enqueue(db, f"pickup.created:{request.id}", "PICKUP_RECEIVED",
                          {"request_ref": request.request_ref},
                          customer_id=request.customer_id, phone=request.phone_snapshot)
    return request


@pickups.get("")
def list_requests(status: str | None = None, page_no: int = 1, db: Session = Depends(get_db),
                  _: User = Depends(require("pickup.manage", "carpet.process"))):
    query = select(PickupRequest).order_by(PickupRequest.preferred_date, PickupRequest.id)
    if status:
        query = query.where(PickupRequest.status == status)
    return page(db, query, page_no)


@pickups.post("", status_code=201)
def create(body: PickupIn, db: Session = Depends(get_db), actor: User = Depends(manage)):
    return row(create_request(db, body, actor.id))


@pickups.get("/{request_id}")
def detail(request_id: int, db: Session = Depends(get_db),
           _: User = Depends(require("pickup.manage", "carpet.process"))):
    found = fetch(db, PickupRequest, request_id)
    child = lambda m: rows(db.scalars(select(m).where(m.pickup_request_id == request_id)))
    return {**row(found), "events": child(PickupRequestEvent), "dispatches": child(PickupDispatch)}


@pickups.post("/{request_id}/confirm")
def confirm(request_id: int, body: Confirm, db: Session = Depends(get_db),
            actor: User = Depends(manage)):
    fetch(db, PickupRequest, request_id)
    found = lock(db, PickupRequest, request_id)
    if found.status not in ("AWAITING_CONFIRMATION", "RESCHEDULED"):
        raise DomainError("This request cannot be confirmed")
    start, end = naive_utc(body.window_start), naive_utc(body.window_end)
    if end <= start:
        raise DomainError("Collection window is invalid")
    found.availability_confirmed_at, found.confirmed_by = utcnow(), actor.id
    found.confirmation_channel, found.status = body.channel, "CONFIRMED"
    event(db, found.id, "CONFIRMED", actor.id,
          f"Window {start.isoformat()}Z to {end.isoformat()}Z. {body.notes or ''}".strip(),
          body.confirmation_ref)
    db.flush()
    return row(found)


@pickups.post("/{request_id}/reschedule")
def reschedule(request_id: int, body: Reschedule, db: Session = Depends(get_db),
               actor: User = Depends(manage)):
    fetch(db, PickupRequest, request_id)
    found = lock(db, PickupRequest, request_id)
    if found.status in ("COLLECTED", "CANCELLED"):
        raise DomainError("This request is closed")
    found.preferred_date, found.status = body.preferred_date, "RESCHEDULED"
    found.availability_confirmed_at = found.confirmed_by = found.confirmation_channel = None
    event(db, found.id, "RESCHEDULED", actor.id, body.reason)
    db.flush()
    return row(found)


@pickups.post("/{request_id}/cancel")
def cancel(request_id: int, reason: str, db: Session = Depends(get_db),
           actor: User = Depends(manage)):
    fetch(db, PickupRequest, request_id)
    found = lock(db, PickupRequest, request_id)
    if found.status == "COLLECTED":
        raise DomainError("Already collected")
    found.status = "CANCELLED"
    event(db, found.id, "CANCELLED", actor.id, reason)
    db.flush()
    return row(found)


@pickups.post("/{request_id}/dispatches", status_code=201)
def dispatch(request_id: int, body: DispatchIn, db: Session = Depends(get_db),
             actor: User = Depends(manage)):
    found = fetch(db, PickupRequest, request_id)
    if found.status != "CONFIRMED":
        raise DomainError("Confirm availability before dispatch")
    created = workflow.create_dispatch(db, request_id, actor.id, body.assigned_user_id)
    created.scheduled_start = naive_utc(body.scheduled_start)
    created.scheduled_end = naive_utc(body.scheduled_end)
    found.status = "DISPATCHED"
    event(db, request_id, "DISPATCHED", actor.id)
    db.flush()
    return row(created)


@dispatches.post("/{dispatch_id}/status")
def dispatch_status(dispatch_id: int, body: DispatchStatus, db: Session = Depends(get_db),
                    actor: User = Depends(manage)):
    fetch(db, PickupDispatch, dispatch_id)
    found = lock(db, PickupDispatch, dispatch_id)
    if found.dispatch_status in ("COMPLETED", "FAILED", "CANCELLED"):
        raise DomainError("Dispatch is closed")
    request = lock(db, PickupRequest, found.pickup_request_id)
    found.dispatch_status = body.status
    if body.status == "EN_ROUTE":
        found.dispatched_at = utcnow()
    elif body.status == "COMPLETED":
        found.completed_at, request.status = utcnow(), "COLLECTED"
    else:
        if not body.failure_reason:
            raise DomainError("A reason is required")
        found.failure_reason = body.failure_reason
        request.status, request.availability_confirmed_at = "AWAITING_CONFIRMATION", None
    event(db, request.id, f"DISPATCH_{body.status}", actor.id, body.failure_reason)
    db.flush()
    return row(found)
