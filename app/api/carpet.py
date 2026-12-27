"""Carpet orders, items, evidence, quotations and storage."""
from datetime import datetime
from decimal import Decimal

from fastapi import Depends
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.common import (fetch, get_db, module, naive_utc, page, require, router, row, rows)
from app.db.session import utcnow
from app.models import (CarpetItem, CarpetItemService, CarpetMeasurement, CarpetOrder,
                        CarpetRelease, CarpetStatusHistory, Collection, CollectionItem,
                        ConditionRecord, ConditionRecordFile, Customer, FileAsset,
                        PickupRequest, QualityCheck, Quotation, QuotationLine, StorageAccrual,
                        StoragePolicySnapshot, User)
from app.services import carpet, storage, workflow
from app.services.common import DomainError, audit, has_permission, lock
from app.services.releases import order_invoices, release_blockers
from app.services.payments import payment_state
from app.services import settings

orders = router("/carpet-orders", "carpet", module("CARPET"))
items = router("/carpet-items", "carpet", module("CARPET"))
quotations = router("/quotations", "carpet", module("CARPET"))
storage_api = router("/storage", "storage", module("CARPET"))
staff = require("carpet.process", "carpet.measure", "order.release")
process = require("carpet.process")


class ItemIn(BaseModel):
    description: str | None = Field(None, max_length=500)
    service_ids: list[int] = []


class OrderIn(BaseModel):
    customer_id: int
    source_code: str = Field("WALK_IN", pattern="^(WALK_IN|PICKUP|EMPLOYEE)$")
    fulfillment_method: str = Field(pattern="^(COLLECTION|DELIVERY)$")
    pickup_request_id: int | None = None
    notes: str | None = None
    items: list[ItemIn] = Field(default_factory=list, max_length=200)


class CollectionIn(BaseModel):
    item_ids: list[int] = Field(min_length=1)
    dispatch_id: int | None = None
    collected_at: datetime | None = None
    notes: str | None = None


class MeasurementIn(BaseModel):
    length_m: Decimal = Field(gt=0, max_digits=9, decimal_places=3)
    width_m: Decimal = Field(gt=0, max_digits=9, decimal_places=3)
    correction_reason: str | None = Field(None, max_length=500)


class ConditionIn(BaseModel):
    record_type: str = Field(pattern="^(PRE_CLEANING|POST_CLEANING)$")
    notes: str | None = None
    file_ids: list[int] = Field(min_length=1, max_length=20)


class StatusIn(BaseModel):
    status: str = Field(max_length=30)
    reason: str | None = Field(None, max_length=500)
    waive_evidence: bool = False


class Inspection(BaseModel):
    result: str = Field(pattern="^(PASS|FAIL)$")
    notes: str | None = None


class DiscountIn(BaseModel):
    carpet_item_id: int
    service_id: int
    amount: Decimal = Field(gt=0, max_digits=12, decimal_places=2)
    reason: str = Field(min_length=3, max_length=255)


class QuoteIn(BaseModel):
    discounts: list[DiscountIn] = []


class Approval(BaseModel):
    evidence: str = Field(min_length=3, max_length=500)


@orders.get("")
def list_orders(status: str | None = None, customer_id: int | None = None, page_no: int = 1,
                db: Session = Depends(get_db), _: User = Depends(staff)):
    query = select(CarpetOrder).order_by(CarpetOrder.id.desc())
    if status:
        query = query.where(CarpetOrder.order_status == status)
    if customer_id:
        query = query.where(CarpetOrder.customer_id == customer_id)
    return page(db, query, page_no)


@orders.post("", status_code=201)
def create_order(body: OrderIn, db: Session = Depends(get_db), actor: User = Depends(process)):
    fetch(db, Customer, body.customer_id)
    if body.pickup_request_id:
        request = fetch(db, PickupRequest, body.pickup_request_id)
        request = lock(db, PickupRequest, request.id)
        if request.availability_confirmed_at is None or request.status == "CANCELLED":
            raise DomainError("The pickup request is not approved")
        request.customer_id = body.customer_id
    order = carpet.create_order(
        db, body.customer_id, actor.id, body.source_code, body.fulfillment_method,
        [(i.description, i.service_ids) for i in body.items], body.pickup_request_id, body.notes)
    return row(order)


@orders.get("/{order_id}")
def order_detail(order_id: int, db: Session = Depends(get_db), _: User = Depends(staff)):
    order = fetch(db, CarpetOrder, order_id)
    found = db.scalars(select(CarpetItem).where(CarpetItem.carpet_order_id == order_id)).all()
    quotes = db.scalars(select(Quotation).where(Quotation.carpet_order_id == order_id)).all()
    invoices = order_invoices(db, order_id)
    return {**row(order), "items": rows(found), "quotations": rows(quotes),
            "invoices": [{**row(i), **payment_state(db, i)} for i in invoices]}


@orders.post("/{order_id}/items", status_code=201)
def add_item(order_id: int, body: ItemIn, db: Session = Depends(get_db),
             actor: User = Depends(process)):
    fetch(db, CarpetOrder, order_id)
    order = lock(db, CarpetOrder, order_id)
    created = carpet.add_item(db, order, body.description, body.service_ids, actor.id)
    carpet.refresh_order_status(db, order_id)
    return row(created)


@orders.post("/{order_id}/collections", status_code=201)
def collect(order_id: int, body: CollectionIn, db: Session = Depends(get_db),
            actor: User = Depends(require("carpet.process", "pickup.manage"))):
    fetch(db, CarpetOrder, order_id)
    order = lock(db, CarpetOrder, order_id)
    collection = Collection(carpet_order_id=order_id, dispatch_id=body.dispatch_id,
                            collected_by=actor.id, collection_notes=body.notes,
                            collected_at=naive_utc(body.collected_at) or utcnow())
    db.add(collection)
    db.flush()
    for item_id in set(body.item_ids):
        if fetch(db, CarpetItem, item_id).carpet_order_id != order_id:
            raise DomainError("Item belongs to another order")
        db.add(CollectionItem(collection_id=collection.id, carpet_item_id=item_id,
                              carpet_order_id=order_id))
    order.received_at = order.received_at or collection.collected_at
    db.flush()
    return row(collection)


@orders.post("/{order_id}/quote", status_code=201)
def quote(order_id: int, body: QuoteIn, db: Session = Depends(get_db),
          actor: User = Depends(require("carpet.measure", "invoice.issue"))):
    fetch(db, CarpetOrder, order_id)
    discounts = {(d.carpet_item_id, d.service_id): carpet.Discount(d.amount, d.reason)
                 for d in body.discounts}
    return row(carpet.create_quotation(db, order_id, actor.id, discounts))


@orders.post("/{order_id}/invoices", status_code=201)
def invoice(order_id: int, db: Session = Depends(get_db),
            actor: User = Depends(require("invoice.issue"))):
    fetch(db, CarpetOrder, order_id)
    return rows(carpet.invoice_order(db, order_id, actor.id))


@orders.post("/{order_id}/storage-invoice", status_code=201)
def bill_storage(order_id: int, db: Session = Depends(get_db),
                 actor: User = Depends(require("invoice.issue"))):
    """Bring accrual up to date, then invoice all unbilled days."""
    fetch(db, CarpetOrder, order_id)
    clock = settings.get(db, "storage.clock_event")
    for item in db.scalars(select(CarpetItem).where(
            CarpetItem.carpet_order_id == order_id, CarpetItem.released_at.is_(None),
            CarpetItem.item_status == "READY")).all():
        if clock == "READY" or item.ready_notified_at:
            storage.accrue(db, storage.create_snapshot(db, item.id).id)
    return row(storage.issue_storage_invoice(
        db, order_id, actor.id, Decimal(settings.get(db, "billing.storage_tax_rate")),
        settings.get(db, "billing.tax_inclusive")))


@orders.get("/{order_id}/storage")
def order_storage(order_id: int, db: Session = Depends(get_db), _: User = Depends(staff)):
    fetch(db, CarpetOrder, order_id)
    snapshots = db.scalars(select(StoragePolicySnapshot)
                           .where(StoragePolicySnapshot.carpet_order_id == order_id)).all()
    return [{**row(s), "accruals": rows(db.scalars(select(StorageAccrual).where(
        StorageAccrual.policy_snapshot_id == s.id).order_by(StorageAccrual.billing_date)))}
        for s in snapshots]


@items.get("/{item_id}")
def item_detail(item_id: int, db: Session = Depends(get_db), _: User = Depends(staff)):
    item = fetch(db, CarpetItem, item_id)
    child = lambda m: rows(db.scalars(select(m).where(m.carpet_item_id == item_id).order_by(m.id)))
    evidence = db.execute(
        select(ConditionRecordFile.condition_record_id, ConditionRecordFile.file_asset_id)
        .join(ConditionRecord, ConditionRecord.id == ConditionRecordFile.condition_record_id)
        .where(ConditionRecord.carpet_item_id == item_id)).all()
    return {**row(item), "services": child(CarpetItemService),
            "measurements": child(CarpetMeasurement),
            "conditions": [{**c, "file_ids": [f for r, f in evidence if r == c["id"]]}
                           for c in child(ConditionRecord)],
            "history": child(CarpetStatusHistory), "inspections": child(QualityCheck),
            "releases": child(CarpetRelease),
            "release_blockers": release_blockers(db, item.carpet_order_id, item.id)}


@items.post("/{item_id}/services/{service_id}", status_code=201)
def add_service(item_id: int, service_id: int, db: Session = Depends(get_db),
                actor: User = Depends(process)):
    fetch(db, CarpetItem, item_id)
    return row(carpet.add_item_service(db, item_id, service_id, actor.id))


@items.delete("/{item_id}/services/{service_id}", status_code=204)
def cancel_service(item_id: int, service_id: int, db: Session = Depends(get_db),
                   actor: User = Depends(process)):
    found = db.scalar(select(CarpetItemService).where(
        CarpetItemService.carpet_item_id == item_id,
        CarpetItemService.service_id == service_id))
    if found is None:
        raise DomainError("Service is not on this item")
    found.status = "CANCELLED"
    audit(db, actor.id, "carpet.service_cancel", "carpet_item", item_id,
          after={"service_id": service_id})


@items.post("/{item_id}/assign")
def assign(item_id: int, user_id: int, db: Session = Depends(get_db),
           _: User = Depends(process)):
    fetch(db, User, user_id)
    item = fetch(db, CarpetItem, item_id)
    item.assigned_user_id = user_id
    db.flush()
    db.refresh(item)
    return row(item)


@items.post("/{item_id}/measurements", status_code=201)
def measure(item_id: int, body: MeasurementIn, db: Session = Depends(get_db),
            actor: User = Depends(require("carpet.measure"))):
    item = fetch(db, CarpetItem, item_id)
    lock(db, CarpetOrder, item.carpet_order_id)
    created = workflow.add_measurement(db, item_id, body.length_m, body.width_m, actor.id,
                                       body.correction_reason)
    if item.item_status == "AWAITING_MEASUREMENT":
        carpet.transition(db, item_id, "AWAITING_CONDITION", actor.id)
    if created.revision_no > 1:
        audit(db, actor.id, "carpet.measurement_correction", "carpet_item", item_id,
              after={"revision": created.revision_no}, reason=body.correction_reason)
    return row(created)


@items.post("/{item_id}/condition-records", status_code=201)
def condition(item_id: int, body: ConditionIn, db: Session = Depends(get_db),
              actor: User = Depends(require("carpet.measure", "carpet.process"))):
    fetch(db, CarpetItem, item_id)
    record = ConditionRecord(carpet_item_id=item_id, record_type=body.record_type,
                             notes=body.notes, recorded_by=actor.id,
                             is_required_for_cleaning=body.record_type == "PRE_CLEANING")
    db.add(record)
    db.flush()
    for order, file_id in enumerate(dict.fromkeys(body.file_ids)):
        if not fetch(db, FileAsset, file_id).mime_type.startswith("image/"):
            raise DomainError("Condition evidence must be a photograph")
        db.add(ConditionRecordFile(condition_record_id=record.id, file_asset_id=file_id,
                                   sort_order=order))
    db.flush()
    return row(record)


@items.post("/{item_id}/status")
def status(item_id: int, body: StatusIn, db: Session = Depends(get_db),
           actor: User = Depends(process)):
    fetch(db, CarpetItem, item_id)
    if body.waive_evidence and not has_permission(db, actor.id, "carpet.condition_override"):
        raise DomainError("You may not waive condition evidence")
    return row(carpet.transition(db, item_id, body.status, actor.id, body.reason,
                                 body.waive_evidence))


@items.post("/{item_id}/inspections", status_code=201)
def inspect(item_id: int, body: Inspection, db: Session = Depends(get_db),
            actor: User = Depends(process)):
    fetch(db, CarpetItem, item_id)
    return row(carpet.inspect(db, item_id, body.result, actor.id, body.notes))


@quotations.get("/{quotation_id}")
def quotation(quotation_id: int, db: Session = Depends(get_db), _: User = Depends(staff)):
    found = fetch(db, Quotation, quotation_id)
    return {**row(found), "lines": rows(db.scalars(select(QuotationLine).where(
        QuotationLine.quotation_id == quotation_id)))}


@quotations.post("/{quotation_id}/approve")
def approve(quotation_id: int, body: Approval, db: Session = Depends(get_db),
            actor: User = Depends(require("carpet.process", "invoice.issue"))):
    fetch(db, Quotation, quotation_id)
    return row(carpet.approve_quotation(db, quotation_id, actor.id, body.evidence))


@storage_api.get("/overdue")
def overdue(db: Session = Depends(get_db), _: User = Depends(staff)):
    result = []
    query = (select(StoragePolicySnapshot, CarpetItem)
             .join(CarpetItem, CarpetItem.carpet_order_id == StoragePolicySnapshot.carpet_order_id)
             .where((StoragePolicySnapshot.carpet_item_id == CarpetItem.id)
                    | (StoragePolicySnapshot.carpet_item_id.is_(None)),
                    CarpetItem.released_at.is_(None), CarpetItem.item_status != "CANCELLED"))
    for snapshot, item in db.execute(query):
        days = (storage.local_date(utcnow(), snapshot.timezone_snapshot)
                - snapshot.grace_end_local_date).days
        if days > 0:
            amounts = db.scalars(select(StorageAccrual.amount).where(
                StorageAccrual.policy_snapshot_id == snapshot.id)).all()
            result.append({"item": row(item), "snapshot_id": snapshot.id,
                           "scope": snapshot.charge_scope_snapshot, "days_overdue": days,
                           "accrued": str(sum(amounts, Decimal("0.00")))})
    return result
