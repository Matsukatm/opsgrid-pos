"""Storage-fee snapshots, idempotent daily accrual and storage invoicing.

Lock order: carpet order row first. Cancelled items never accrue.
"""
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.session import utcnow
from app.models import (CarpetItem, CarpetOrder, CarpetRelease, Invoice, InvoiceLine,
                        InvoiceSource, StorageAccrual, StorageAccrualInvoicing, StoragePolicy,
                        StoragePolicySnapshot)
from app.services.billing import issue_invoice
from app.services.common import (ZERO, DomainError, atomic, business_profile, lock, money,
                                 require_setting)
from app.services.numbering import next_number


def local_date(moment: datetime, zone_name: str) -> date:
    return moment.replace(tzinfo=timezone.utc).astimezone(ZoneInfo(zone_name)).date()


def _event_time(session: Session, item: CarpetItem) -> datetime:
    clock = require_setting(session, "storage.clock_event", str, ("READY", "NOTIFIED"))
    value = item.ready_at if clock == "READY" else item.ready_notified_at
    if value is None:
        raise DomainError(f"Item {item.id} has not reached the storage clock event")
    return value


def _order_items(session: Session, order_id: int) -> list[CarpetItem]:
    return list(session.scalars(select(CarpetItem).where(
        CarpetItem.carpet_order_id == order_id, CarpetItem.item_status != "CANCELLED")))


@atomic
def create_snapshot(session: Session, carpet_item_id: int) -> StoragePolicySnapshot:
    item = session.get(CarpetItem, carpet_item_id)
    if item is None or item.item_status == "CANCELLED":
        raise DomainError("Item not found or cancelled")
    lock(session, CarpetOrder, item.carpet_order_id)
    item = lock(session, CarpetItem, carpet_item_id)
    existing = session.scalar(select(StoragePolicySnapshot).where(
        StoragePolicySnapshot.carpet_order_id == item.carpet_order_id,
        (StoragePolicySnapshot.carpet_item_id == item.id)
        | (StoragePolicySnapshot.charge_scope_snapshot == "ORDER")))
    if existing:
        return existing
    event_time = _event_time(session, item)
    matches = []
    for policy in session.scalars(select(StoragePolicy).where(StoragePolicy.is_active.is_(True))):
        day = local_date(event_time, policy.timezone_name)
        if policy.effective_from <= day and (policy.effective_to is None or day <= policy.effective_to):
            matches.append(policy)
    if len(matches) != 1:
        raise DomainError("Exactly one active storage policy must apply")
    policy = matches[0]
    if policy.charge_scope == "ORDER":
        anchor = require_setting(session, "storage.order_clock_anchor", str,
                                 ("FIRST_ITEM", "LAST_ITEM"))
        others = _order_items(session, item.carpet_order_id)
        if anchor == "FIRST_ITEM":
            clock = require_setting(session, "storage.clock_event", str, ("READY", "NOTIFIED"))
            field = "ready_at" if clock == "READY" else "ready_notified_at"
            others = [other for other in others if getattr(other, field) is not None]
        times = [_event_time(session, other) for other in others]
        event_time = min(times) if anchor == "FIRST_ITEM" else max(times)
    counts_event_day = require_setting(session, "storage.count_event_day", bool)
    offset = policy.grace_calendar_days - (1 if counts_event_day else 0)
    grace_end = local_date(event_time, policy.timezone_name) + timedelta(days=offset)
    snapshot = StoragePolicySnapshot(
        storage_policy_id=policy.id, carpet_order_id=item.carpet_order_id,
        carpet_item_id=item.id if policy.charge_scope == "ITEM" else None,
        grace_days_snapshot=policy.grace_calendar_days, daily_fee_snapshot=policy.daily_fee,
        charge_scope_snapshot=policy.charge_scope, timezone_snapshot=policy.timezone_name,
        clock_started_at=event_time, grace_end_local_date=grace_end,
        accrual_start_local_date=grace_end + timedelta(days=1))
    session.add(snapshot)
    session.flush()
    return snapshot


@atomic
def accrue(session: Session, snapshot_id: int, through: date | None = None) -> list[StorageAccrual]:
    """Insert missing days only, so repeated runs are safe."""
    snapshot = session.get(StoragePolicySnapshot, snapshot_id)
    if snapshot is None:
        raise DomainError("Snapshot not found")
    lock(session, CarpetOrder, snapshot.carpet_order_id)
    charge_release_day = require_setting(session, "storage.charge_release_day", bool)
    last = local_date(utcnow(), snapshot.timezone_snapshot)
    if not charge_release_day:
        last -= timedelta(days=1)
    if through is not None:
        last = min(last, through)
    if snapshot.charge_scope_snapshot == "ITEM":
        item_ids = [snapshot.carpet_item_id]
    else:
        item_ids = [item.id for item in _order_items(session, snapshot.carpet_order_id)]
    released = dict(session.execute(select(
        CarpetRelease.carpet_item_id, CarpetRelease.released_at).where(
        CarpetRelease.carpet_item_id.in_(item_ids), CarpetRelease.voided_at.is_(None))).all())
    if item_ids and len(released) == len(item_ids):
        final = local_date(max(released.values()), snapshot.timezone_snapshot)
        last = min(last, final if charge_release_day else final - timedelta(days=1))
    if not item_ids:
        return []
    done = set(session.scalars(select(StorageAccrual.billing_date).where(
        StorageAccrual.policy_snapshot_id == snapshot.id)))
    created = []
    day = snapshot.accrual_start_local_date
    while day <= last:
        if day not in done:
            created.append(StorageAccrual(policy_snapshot_id=snapshot.id, billing_date=day,
                                          amount=snapshot.daily_fee_snapshot))
        day += timedelta(days=1)
    session.add_all(created)
    session.flush()
    return created


def uninvoiced_accruals(session: Session, order_id: int) -> list[StorageAccrual]:
    return list(session.scalars(
        select(StorageAccrual)
        .join(StoragePolicySnapshot, StoragePolicySnapshot.id == StorageAccrual.policy_snapshot_id)
        .outerjoin(StorageAccrualInvoicing, StorageAccrualInvoicing.accrual_id == StorageAccrual.id)
        .where(StoragePolicySnapshot.carpet_order_id == order_id,
               StorageAccrualInvoicing.accrual_id.is_(None), StorageAccrual.amount > 0)
        .order_by(StorageAccrual.billing_date)))


@atomic
def issue_storage_invoice(session: Session, order_id: int, actor_id: int,
                          tax_rate: Decimal, tax_inclusive: bool) -> Invoice:
    """Bill all unbilled storage days. tax_rate is a fraction, e.g. Decimal('0.16')."""
    if not isinstance(tax_rate, Decimal) or tax_rate < 0:
        raise DomainError("tax_rate must be a non-negative Decimal")
    order = lock(session, CarpetOrder, order_id)
    accruals = uninvoiced_accruals(session, order_id)
    if not accruals:
        raise DomainError("No unbilled storage charges")
    groups: dict[Decimal, list[StorageAccrual]] = {}
    for accrual in accruals:
        groups.setdefault(accrual.amount, []).append(accrual)
    invoice = Invoice(
        invoice_ref=next_number(session, "INVOICE"), customer_id=order.customer_id,
        currency_code=business_profile(session).currency_code, tax_inclusive=tax_inclusive,
        subtotal=ZERO, discount_total=ZERO, tax_total=ZERO, total=ZERO, created_by=actor_id)
    session.add(invoice)
    session.flush()
    session.add(InvoiceSource(invoice_id=invoice.id, carpet_order_id=order_id))
    subtotal = tax_total = total = ZERO
    for rate, rows in groups.items():
        gross = money(rate * len(rows))
        divisor = Decimal(1) + tax_rate if tax_inclusive else Decimal(1)
        tax = money(gross * tax_rate / divisor)
        line_total = gross if tax_inclusive else gross + tax
        line = InvoiceLine(
            invoice_id=invoice.id, line_type="STORAGE",
            description_snapshot=f"Storage fee, {len(rows)} day charge(s)",
            quantity=Decimal(len(rows)), unit_code="DAY", unit_price=rate,
            tax_inclusive=tax_inclusive, gross_amount=gross, discount_amount=ZERO,
            tax_rate=tax_rate, tax_amount=tax, line_total=line_total)
        session.add(line)
        session.flush()
        session.add_all([StorageAccrualInvoicing(accrual_id=row.id, invoice_line_id=line.id)
                         for row in rows])
        subtotal, tax_total, total = subtotal + gross, tax_total + tax, total + line_total
    invoice.subtotal, invoice.tax_total, invoice.total = subtotal, tax_total, total
    session.flush()
    return issue_invoice(session, invoice.id, actor_id)
