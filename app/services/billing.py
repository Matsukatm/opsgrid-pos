"""Invoices, adjustment notes, payments, allocations and refunds.

Lock order: payment first, then invoice.
balance      = invoice.total + issued debits - issued credits - net allocations
unallocated  = payment.amount - net allocations - live refunds
"""
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db.session import utcnow
from app.models import (AdjustmentNote, AdjustmentNoteLine, Invoice, InvoiceLine, InvoiceSource,
                        Payment, PaymentAllocation, PaymentStatusHistory, Refund)
from app.services.common import (ZERO, DomainError, atomic, audit, lock, positive_money,
                                 require_setting, require_text)
from app.services.numbering import next_number

DEAD_REFUNDS = ("REJECTED", "FAILED")


def _sum(session: Session, column, *conditions) -> Decimal:
    return session.scalar(select(func.coalesce(func.sum(column), 0)).where(*conditions)) or ZERO


def invoice_balance(session: Session, invoice_id: int) -> Decimal:
    invoice = session.get(Invoice, invoice_id)
    if invoice is None or invoice.status != "ISSUED":
        raise DomainError("Balance exists only for issued invoices")
    notes = {
        kind: _sum(session, AdjustmentNote.total, AdjustmentNote.invoice_id == invoice_id,
                   AdjustmentNote.note_type == kind, AdjustmentNote.status == "ISSUED")
        for kind in ("DEBIT", "CREDIT")
    }
    paid = _sum(session, PaymentAllocation.amount, PaymentAllocation.invoice_id == invoice_id)
    return invoice.total + notes["DEBIT"] - notes["CREDIT"] - paid


def unallocated_amount(session: Session, payment_id: int) -> Decimal:
    payment = session.get(Payment, payment_id)
    if payment is None:
        raise DomainError("Payment not found")
    allocated = _sum(session, PaymentAllocation.amount, PaymentAllocation.payment_id == payment_id)
    refunded = _sum(session, Refund.amount, Refund.payment_id == payment_id,
                    Refund.status.not_in(DEAD_REFUNDS))
    return payment.amount - allocated - refunded


@atomic
def issue_invoice(session: Session, invoice_id: int, actor_id: int) -> Invoice:
    invoice = lock(session, Invoice, invoice_id)
    if invoice.status != "DRAFT":
        raise DomainError("Invoice is already issued")
    lines = session.scalars(select(InvoiceLine).where(InvoiceLine.invoice_id == invoice_id)).all()
    sources = session.scalars(
        select(InvoiceSource).where(InvoiceSource.invoice_id == invoice_id)).all()
    if not lines or not sources:
        raise DomainError("An invoice needs at least one line and one source")
    if len(sources) > 1 and not require_setting(session, "billing.allow_combined_invoices", bool):
        kinds = {source.carpet_order_id is None for source in sources}
        if len(kinds) > 1:
            raise DomainError("Combined-module invoices are disabled")
    if any(line.tax_inclusive != invoice.tax_inclusive for line in lines):
        raise DomainError("Line and header tax treatment differ")
    expected = (sum((l.gross_amount for l in lines), ZERO),
                sum((l.discount_amount for l in lines), ZERO),
                sum((l.tax_amount for l in lines), ZERO),
                sum((l.line_total for l in lines), ZERO))
    if expected != (invoice.subtotal, invoice.discount_total, invoice.tax_total, invoice.total):
        raise DomainError("Header totals do not match the lines")
    invoice.status, invoice.issued_at = "ISSUED", utcnow()
    audit(session, actor_id, "invoice.issue", "invoice", invoice.id,
          after={"total": str(invoice.total)})
    session.flush()
    return invoice


@atomic
def issue_adjustment_note(session: Session, note_id: int, actor_id: int) -> AdjustmentNote:
    note = session.get(AdjustmentNote, note_id)
    if note is None:
        raise DomainError("Adjustment note not found")
    lock(session, Invoice, note.invoice_id)
    note = lock(session, AdjustmentNote, note_id)
    if note.status != "DRAFT":
        raise DomainError("Note is already issued")
    line_total = _sum(session, AdjustmentNoteLine.amount,
                      AdjustmentNoteLine.adjustment_note_id == note_id)
    if line_total != note.total:
        raise DomainError("Note total does not match its lines")
    if note.note_type == "CREDIT" and note.total > invoice_balance(session, note.invoice_id):
        raise DomainError("Credit exceeds the balance; reverse allocations first")
    note.status, note.issued_at, note.approved_by = "ISSUED", utcnow(), actor_id
    audit(session, actor_id, "adjustment.issue", "adjustment_note", note.id,
          after={"type": note.note_type, "total": str(note.total)}, reason=note.reason)
    session.flush()
    return note


@atomic
def set_payment_status(session: Session, payment_id: int, status: str, actor_id: int | None,
                       provider_reference: str | None = None) -> Payment:
    payment = lock(session, Payment, payment_id)
    if status == payment.payment_status:
        return payment
    if payment.payment_status == "CONFIRMED" or status not in ("CONFIRMED", "FAILED"):
        raise DomainError("Invalid payment status transition")
    session.add(PaymentStatusHistory(payment_id=payment.id, from_status=payment.payment_status,
                                     to_status=status, changed_by=actor_id))
    payment.payment_status = status
    payment.provider_reference = provider_reference or payment.provider_reference
    if status == "CONFIRMED":
        payment.received_at = payment.received_at or utcnow()
    session.flush()
    return payment


@atomic
def allocate_payment(session: Session, payment_id: int, invoice_id: int, amount: Decimal,
                     actor_id: int | None, idempotency_key: str) -> PaymentAllocation:
    amount = positive_money(amount)
    key = require_text(idempotency_key, "Idempotency key")
    payment = lock(session, Payment, payment_id)
    invoice = lock(session, Invoice, invoice_id)
    existing = session.scalar(
        select(PaymentAllocation).where(PaymentAllocation.idempotency_key == key))
    if existing:
        if (existing.payment_id, existing.invoice_id, existing.amount) != (payment_id, invoice_id, amount):
            raise DomainError("Idempotency key reused with different data")
        return existing
    if payment.payment_status != "CONFIRMED" or invoice.status != "ISSUED":
        raise DomainError("Requires a confirmed payment and an issued invoice")
    if payment.currency_code != invoice.currency_code:
        raise DomainError("Currency mismatch")
    if amount > unallocated_amount(session, payment_id):
        raise DomainError("Amount exceeds unallocated payment")
    if amount > invoice_balance(session, invoice_id):
        raise DomainError("Amount exceeds invoice balance")
    row = PaymentAllocation(payment_id=payment_id, invoice_id=invoice_id, entry_type="ALLOCATE",
                            amount=amount, allocated_by=actor_id, idempotency_key=key)
    session.add(row)
    session.flush()
    return row


@atomic
def reverse_allocation(session: Session, allocation_id: int, amount: Decimal, actor_id: int,
                       reason: str, idempotency_key: str,
                       refund_id: int | None = None) -> PaymentAllocation:
    amount = positive_money(amount)
    original = session.get(PaymentAllocation, allocation_id)
    if original is None or original.entry_type != "ALLOCATE":
        raise DomainError("Only an ALLOCATE entry can be reversed")
    lock(session, Payment, original.payment_id)
    lock(session, Invoice, original.invoice_id)
    existing = session.scalar(
        select(PaymentAllocation).where(PaymentAllocation.idempotency_key == idempotency_key))
    if existing:
        if existing.reverses_allocation_id != allocation_id or existing.amount != -amount:
            raise DomainError("Idempotency key reused with different data")
        return existing
    reversed_total = -_sum(session, PaymentAllocation.amount,
                           PaymentAllocation.reverses_allocation_id == allocation_id)
    if amount > original.amount - reversed_total:
        raise DomainError("Reversal exceeds the remaining allocation")
    row = PaymentAllocation(
        payment_id=original.payment_id, invoice_id=original.invoice_id, entry_type="REVERSAL",
        amount=-amount, reverses_allocation_id=allocation_id, refund_id=refund_id,
        reason=require_text(reason, "Reason"), allocated_by=actor_id,
        idempotency_key=require_text(idempotency_key, "Idempotency key"))
    session.add(row)
    audit(session, actor_id, "allocation.reverse", "payment_allocation", allocation_id,
          after={"amount": str(amount)}, reason=reason)
    session.flush()
    return row


@atomic
def request_refund(session: Session, payment_id: int, amount: Decimal, actor_id: int, reason: str,
                   idempotency_key: str, refund_type: str = "REFUND",
                   reversals: tuple[tuple[int, Decimal], ...] = ()) -> Refund:
    """reversals: (allocation_id, amount) pairs to free allocated money for this refund."""
    amount = positive_money(amount)
    key = require_text(idempotency_key, "Idempotency key")
    payment = lock(session, Payment, payment_id)
    existing = session.scalar(select(Refund).where(Refund.idempotency_key == key))
    if existing:
        if (existing.payment_id, existing.amount, existing.refund_type) != (payment_id, amount, refund_type):
            raise DomainError("Idempotency key reused with different data")
        return existing
    if payment.payment_status != "CONFIRMED":
        raise DomainError("Only confirmed payments can be refunded")
    refund = Refund(refund_ref=next_number(session, "REFUND"), payment_id=payment_id,
                    refund_type=refund_type, amount=amount, reason=require_text(reason, "Reason"),
                    idempotency_key=key, requested_by=actor_id)
    session.add(refund)
    session.flush()
    for index, (allocation_id, part) in enumerate(reversals):
        allocation = session.get(PaymentAllocation, allocation_id)
        if allocation is None or allocation.payment_id != payment_id:
            raise DomainError("Allocation does not belong to this payment")
        reverse_allocation(session, allocation_id, part, actor_id, reason,
                           f"refund-{refund.id}-{index}", refund.id)
    if unallocated_amount(session, payment_id) < 0:
        raise DomainError("Refund exceeds unallocated money; include enough reversals")
    audit(session, actor_id, "refund.request", "refund", refund.id,
          after={"amount": str(amount)}, reason=reason)
    session.flush()
    return refund


@atomic
def set_refund_status(session: Session, refund_id: int, status: str, actor_id: int,
                      provider_reference: str | None = None) -> Refund:
    """A rejected or failed refund frees the money; re-allocate it explicitly."""
    refund = lock(session, Refund, refund_id)
    allowed = {"REQUESTED": ("APPROVED", "REJECTED"), "APPROVED": ("COMPLETED", "FAILED")}
    if status not in allowed.get(refund.status, ()):
        raise DomainError("Invalid refund status transition")
    before = refund.status
    refund.status = status
    refund.provider_reference = provider_reference or refund.provider_reference
    if status in ("APPROVED", "REJECTED"):
        refund.approved_by = actor_id
    else:
        refund.processed_at = utcnow()
    audit(session, actor_id, "refund.status", "refund", refund.id,
          before={"status": before}, after={"status": status})
    session.flush()
    return refund
