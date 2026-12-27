"""Carpet release with a configurable payment gate and duplicate protection.

release.payment_rule
  ORDER_SETTLED  every order invoice is paid before any carpet leaves (default).
  ITEM_COVERAGE  on each invoice, money paid must cover this carpet plus carpets already
                 released, plus shared charges as release.shared_charge_rule says.
                 With billing.invoice_scope=ITEM this is true per-carpet settlement.
"""
from collections import defaultdict
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.session import utcnow
from app.models import (AdjustmentNote, AdjustmentNoteLine, CarpetItem, CarpetOrder,
                        CarpetRelease, CarpetStatusHistory, DeliveryItem, Invoice, InvoiceLine,
                        InvoiceSource, StorageAccrual, StorageAccrualInvoicing, StoragePolicy,
                        StoragePolicySnapshot)
from app.services import settings
from app.services.billing import invoice_balance
from app.services.common import (ZERO, ConfigurationError, DomainError, atomic, audit,
                                 has_permission, lock, money, require_text)
from app.services.storage import accrue, create_snapshot, uninvoiced_accruals


def _line_shares(session: Session, line: InvoiceLine) -> dict[int | None, Decimal]:
    """Who owes a line: {carpet_item_id or None for shared: amount}."""
    if line.carpet_item_id:
        return {line.carpet_item_id: line.line_total}
    rows = session.execute(
        select(StoragePolicySnapshot.carpet_item_id, StorageAccrual.amount)
        .join(StorageAccrual, StorageAccrual.policy_snapshot_id == StoragePolicySnapshot.id)
        .join(StorageAccrualInvoicing, StorageAccrualInvoicing.accrual_id == StorageAccrual.id)
        .where(StorageAccrualInvoicing.invoice_line_id == line.id)).all()
    base = sum((amount for _, amount in rows), ZERO)
    if not base:
        return {None: line.line_total}
    shares: dict[int | None, Decimal] = defaultdict(lambda: ZERO)
    for item_id, amount in rows:
        shares[item_id] += line.line_total * amount / base
    return {key: money(value) for key, value in shares.items()}


def order_invoices(session: Session, order_id: int) -> list[Invoice]:
    return list(session.scalars(
        select(Invoice).join(InvoiceSource, InvoiceSource.invoice_id == Invoice.id)
        .where(InvoiceSource.carpet_order_id == order_id, Invoice.status == "ISSUED")))


def refresh_storage(session: Session, order_id: int) -> None:
    """Snapshot and accrue now, so a stopped worker cannot let storage fees be skipped."""
    if session.scalar(select(StoragePolicy.id).where(StoragePolicy.is_active.is_(True)).limit(1)):
        clock = settings.get(session, "storage.clock_event")
        ready = session.scalars(select(CarpetItem).where(
            CarpetItem.carpet_order_id == order_id, CarpetItem.item_status == "READY")).all()
        for item in ready:
            if clock == "NOTIFIED" and item.ready_notified_at is None:
                continue
            try:
                create_snapshot(session, item.id)
            except ConfigurationError:
                raise
            except DomainError:
                continue  # e.g. ORDER scope still waiting for other carpets
    for snapshot_id in session.scalars(select(StoragePolicySnapshot.id).where(
            StoragePolicySnapshot.carpet_order_id == order_id)).all():
        accrue(session, snapshot_id)


def release_blockers(session: Session, order_id: int, item_id: int) -> list[str]:
    rule = settings.get(session, "release.payment_rule")
    invoices = order_invoices(session, order_id)
    unbilled = uninvoiced_accruals(session, order_id)
    reasons = []
    if rule == "ORDER_SETTLED":
        billed = set(session.scalars(select(InvoiceLine.carpet_item_id).where(
            InvoiceLine.invoice_id.in_([i.id for i in invoices]))))
        if item_id not in billed:
            reasons.append("carpet has no issued invoice")
        if any(invoice_balance(session, i.id) > 0 for i in invoices):
            reasons.append("outstanding balance")
        if unbilled:
            reasons.append("unbilled storage charges")
        return reasons

    released = set(session.scalars(
        select(CarpetRelease.carpet_item_id)
        .join(CarpetItem, CarpetItem.id == CarpetRelease.carpet_item_id)
        .where(CarpetItem.carpet_order_id == order_id, CarpetRelease.voided_at.is_(None))))
    active = set(session.scalars(select(CarpetItem.id).where(
        CarpetItem.carpet_order_id == order_id, CarpetItem.item_status != "CANCELLED")))
    last = active <= released | {item_id}
    shared_now = (last or settings.get(session, "release.shared_charge_rule")
                  == "SETTLE_BEFORE_ANY")
    billed = False
    for invoice in invoices:
        lines = session.scalars(select(InvoiceLine)
                                .where(InvoiceLine.invoice_id == invoice.id)).all()
        by_line = {line.id: _line_shares(session, line) for line in lines}
        owed: dict[int | None, Decimal] = defaultdict(lambda: ZERO)
        for shares in by_line.values():
            for key, amount in shares.items():
                owed[key] += amount
        total = invoice.total
        notes = session.execute(
            select(AdjustmentNote.note_type, AdjustmentNoteLine.amount,
                   AdjustmentNoteLine.invoice_line_id)
            .join(AdjustmentNoteLine,
                  AdjustmentNoteLine.adjustment_note_id == AdjustmentNote.id)
            .where(AdjustmentNote.invoice_id == invoice.id, AdjustmentNote.status == "ISSUED")).all()
        for kind, amount, line_id in notes:
            signed = amount if kind == "DEBIT" else -amount
            total += signed
            keys = list(by_line.get(line_id, {}))
            owed[keys[0] if len(keys) == 1 else None] += signed
        paid = total - invoice_balance(session, invoice.id)
        billed = billed or any(line.carpet_item_id == item_id for line in lines)
        # On an invoice unrelated to this carpet, only shared charges can block it.
        if item_id not in owed and not (shared_now and owed.get(None, ZERO) > 0):
            continue
        required = sum((owed.get(i, ZERO) for i in released | {item_id}), ZERO)
        if shared_now:
            required += owed.get(None, ZERO)
        if paid < min(required, total):
            reasons.append(f"invoice {invoice.invoice_ref} is not sufficiently paid")
    if not billed:
        reasons.append("carpet has no issued invoice")
    snapshot_ids = {a.policy_snapshot_id for a in unbilled}
    if snapshot_ids:
        scopes = set(session.scalars(select(StoragePolicySnapshot.carpet_item_id)
                                     .where(StoragePolicySnapshot.id.in_(snapshot_ids))))
        if item_id in scopes or (None in scopes and shared_now) or (last and scopes):
            reasons.append("unbilled storage charges")
    return reasons


@atomic
def release_item(session: Session, delivery_id: int, carpet_item_id: int, actor_id: int,
                 override_reason: str | None = None) -> CarpetRelease:
    planned = session.get(DeliveryItem, (delivery_id, carpet_item_id))
    if planned is None:
        raise DomainError("Item is not part of this delivery")
    lock(session, CarpetOrder, planned.carpet_order_id)
    item = lock(session, CarpetItem, carpet_item_id)
    if session.scalar(select(CarpetRelease.id).where(
            CarpetRelease.carpet_item_id == carpet_item_id, CarpetRelease.voided_at.is_(None))):
        raise DomainError("Item has already been released")
    if item.item_status == "CANCELLED":
        raise DomainError("Cancelled items cannot be released through this workflow")
    refresh_storage(session, planned.carpet_order_id)
    blockers = release_blockers(session, planned.carpet_order_id, carpet_item_id)
    if item.item_status != "READY":
        blockers.append("carpet is not ready")
    if blockers:
        if not (override_reason and override_reason.strip()):
            raise DomainError("Release blocked: " + ", ".join(blockers))
        if not has_permission(session, actor_id, "order.release_override"):
            raise DomainError("User may not override release rules")
    release = CarpetRelease(delivery_id=delivery_id, carpet_item_id=carpet_item_id,
                            released_by=actor_id, released_at=utcnow(),
                            override_reason=override_reason if blockers else None)
    session.add(release)
    session.add(CarpetStatusHistory(carpet_item_id=item.id, from_status=item.item_status,
                                    to_status="RELEASED", changed_by=actor_id))
    item.item_status, item.released_at = "RELEASED", release.released_at
    session.flush()
    audit(session, actor_id, "carpet.release", "carpet_item", item.id,
          after={"blockers": blockers}, reason=release.override_reason)
    return release


@atomic
def void_release(session: Session, release_id: int, actor_id: int, reason: str) -> CarpetRelease:
    """Correct a mistaken release without deleting it. Storage accrual resumes."""
    release = session.get(CarpetRelease, release_id)
    if release is None:
        raise DomainError("Release not found")
    item = session.get(CarpetItem, release.carpet_item_id)
    lock(session, CarpetOrder, item.carpet_order_id)
    release = lock(session, CarpetRelease, release_id)
    if release.voided_at is not None:
        raise DomainError("Release is already voided")
    release.voided_at = utcnow()
    release.voided_by = actor_id
    release.void_reason = require_text(reason, "Reason")
    item = lock(session, CarpetItem, release.carpet_item_id)
    session.add(CarpetStatusHistory(carpet_item_id=item.id, from_status=item.item_status,
                                    to_status="READY", changed_by=actor_id, reason=reason))
    item.item_status, item.released_at = "READY", None
    audit(session, actor_id, "carpet.release_void", "carpet_release", release.id, reason=reason)
    session.flush()
    return release
