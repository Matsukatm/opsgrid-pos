"""Collection and delivery, proof, release and release correction."""
import secrets

from fastapi import Depends
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.common import (fetch, get_db, module, module_active, phone_e164, require, router,
                            row, rows)
from app.api.public import consume_code, issue_code
from app.core.errors import ApiError, error_response
from app.core.ratelimit import limit
from app.db.session import utcnow
from app.models import (CarpetItem, CarpetOrder, CarpetRelease, Delivery, DeliveryItem,
                        FileAsset, User)
from app.services import carpet, releases, settings
from app.services.common import DomainError, lock
from app.services.numbering import next_number

deliveries = router("/deliveries", "release", module("CARPET"))
release_api = router("/releases", "release", module("CARPET"))
releaser = require("order.release")


class DeliveryIn(BaseModel):
    carpet_order_id: int
    fulfillment_method: str = Field(pattern="^(COLLECTION|DELIVERY)$")
    item_ids: list[int] = Field(min_length=1)
    recipient_name: str | None = Field(None, max_length=150)
    recipient_phone: str | None = None
    destination: str | None = None
    assigned_user_id: int | None = None
    notes: str | None = None


class Complete(BaseModel):
    recipient_name: str = Field(min_length=1, max_length=150)
    otp: str | None = Field(None, max_length=10)
    proof_file_id: int | None = None
    override_reason: str | None = Field(None, max_length=500)


def _open(db: Session, delivery_id: int) -> Delivery:
    fetch(db, Delivery, delivery_id)
    found = lock(db, Delivery, delivery_id)
    if found.delivery_status in ("COMPLETED", "FAILED"):
        raise DomainError("Delivery is closed")
    return found


@deliveries.post("", status_code=201)
def create(body: DeliveryIn, db: Session = Depends(get_db), actor: User = Depends(releaser)):
    if body.fulfillment_method == "DELIVERY":
        if not module_active(db, "PICKUP_DELIVERY"):
            raise ApiError(403, "module_disabled", "Delivery is not enabled")
        if not body.destination:
            raise DomainError("A destination is required")
    fetch(db, CarpetOrder, body.carpet_order_id)
    delivery = Delivery(
        delivery_ref=next_number(db, "DELIVERY"), carpet_order_id=body.carpet_order_id,
        fulfillment_method=body.fulfillment_method, assigned_user_id=body.assigned_user_id,
        recipient_name=body.recipient_name, destination_snapshot=body.destination,
        recipient_phone=phone_e164(body.recipient_phone) if body.recipient_phone else None,
        delivery_status="PLANNED", notes=body.notes)
    db.add(delivery)
    db.flush()
    for item_id in set(body.item_ids):
        item = fetch(db, CarpetItem, item_id)
        if item.carpet_order_id != body.carpet_order_id or item.item_status != "READY":
            raise DomainError("Items must be READY and belong to the order")
        db.add(DeliveryItem(delivery_id=delivery.id, carpet_item_id=item_id,
                            carpet_order_id=body.carpet_order_id))
    db.flush()
    return row(delivery)


@deliveries.get("/{delivery_id}")
def detail(delivery_id: int, db: Session = Depends(get_db), _: User = Depends(releaser)):
    found = fetch(db, Delivery, delivery_id)
    planned = db.scalars(select(DeliveryItem).where(DeliveryItem.delivery_id == delivery_id)).all()
    return {**row(found), "items": [
        {"carpet_item_id": p.carpet_item_id,
         "blockers": releases.release_blockers(db, p.carpet_order_id, p.carpet_item_id)}
        for p in planned]}


@deliveries.post("/{delivery_id}/dispatch")
def dispatch(delivery_id: int, db: Session = Depends(get_db), _: User = Depends(releaser)):
    """A delivery leaves only when every planned carpet is clear."""
    found = _open(db, delivery_id)
    lock(db, CarpetOrder, found.carpet_order_id)
    releases.refresh_storage(db, found.carpet_order_id)
    for planned in db.scalars(select(DeliveryItem)
                              .where(DeliveryItem.delivery_id == delivery_id)).all():
        blockers = releases.release_blockers(db, planned.carpet_order_id, planned.carpet_item_id)
        if blockers:
            raise DomainError("Dispatch blocked: " + ", ".join(blockers))
    found.delivery_status, found.dispatched_at = "DISPATCHED", utcnow()
    db.flush()
    return row(found)


@deliveries.post("/{delivery_id}/otp", status_code=202)
def send_otp(delivery_id: int, db: Session = Depends(get_db), _: User = Depends(releaser)):
    found = _open(db, delivery_id)
    if not found.recipient_phone:
        raise DomainError("The delivery has no recipient phone")
    limit("delivery-otp", str(delivery_id), 5, 3600)
    issue_code(db, found.recipient_phone, "DELIVERY", "delivery", found.id,
               f"{secrets.randbelow(10**6):06d}")
    return {"status": "queued"}


@deliveries.post("/{delivery_id}/complete")
def complete(delivery_id: int, body: Complete, db: Session = Depends(get_db),
             actor: User = Depends(releaser)):
    found = _open(db, delivery_id)
    if settings.get(db, "delivery.require_otp"):
        if not consume_code(db, found.recipient_phone or "", "DELIVERY", "delivery", found.id,
                            body.otp or ""):
            return error_response(422, "invalid_code", "The code is wrong or expired")
    if body.proof_file_id:
        fetch(db, FileAsset, body.proof_file_id)
        found.proof_reference = f"file:{body.proof_file_id}"
    planned = db.scalars(select(DeliveryItem).where(DeliveryItem.delivery_id == delivery_id)
                         .order_by(DeliveryItem.carpet_item_id)).all()
    done = [releases.release_item(db, delivery_id, p.carpet_item_id, actor.id,
                                  body.override_reason) for p in planned]
    carpet.refresh_order_status(db, found.carpet_order_id)
    found.recipient_name, found.delivery_status = body.recipient_name, "COMPLETED"
    found.completed_at = utcnow()
    db.flush()
    return {"delivery": row(found), "releases": rows(done)}


@deliveries.post("/{delivery_id}/fail")
def fail(delivery_id: int, reason: str, db: Session = Depends(get_db),
         _: User = Depends(releaser)):
    found = _open(db, delivery_id)
    found.delivery_status, found.notes = "FAILED", f"{found.notes or ''}\nFailed: {reason}".strip()
    db.flush()
    return row(found)


@release_api.post("/{release_id}/void")
def void(release_id: int, reason: str, db: Session = Depends(get_db),
         actor: User = Depends(require("order.release_override"))):
    fetch(db, CarpetRelease, release_id)
    release = releases.void_release(db, release_id, actor.id, reason)
    carpet.refresh_order_status(db, db.get(CarpetItem, release.carpet_item_id).carpet_order_id)
    return row(release)
