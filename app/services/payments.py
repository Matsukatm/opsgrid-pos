"""Manual payments, adjustment notes and receipt data on top of the billing ledger."""
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import (AdjustmentNote, AdjustmentNoteLine, Customer, Invoice, InvoiceLine,
                        Payment, PaymentAllocation)
from app.services import billing, notifications, settings
from app.services.common import (ZERO, DomainError, atomic, business_profile, lock,
                                 positive_money, require_text)
from app.services.numbering import next_number


def create_payment(session: Session, customer_id: int, method: str, amount: Decimal,
                   key: str, actor_id: int | None, reference: str | None = None,
                   phone: str | None = None) -> tuple[Payment, bool]:
    """Return (payment, created). New payments are PENDING."""
    amount, key = positive_money(amount), require_text(key, "Idempotency key")
    existing = session.scalar(select(Payment).where(Payment.idempotency_key == key))
    if existing:
        if (existing.customer_id, existing.payment_method, existing.amount) != (
                customer_id, method, amount):
            raise DomainError("Idempotency key reused with different data")
        return existing, False
    if method not in settings.get(session, "payments.enabled_methods"):
        raise DomainError(f"Payment method {method} is not enabled")
    if session.get(Customer, customer_id) is None:
        raise DomainError("Customer not found")
    payment = Payment(payment_ref=next_number(session, "PAYMENT"), customer_id=customer_id,
                      payment_method=method, amount=amount,
                      currency_code=business_profile(session).currency_code,
                      payment_status="PENDING", provider_reference=reference,
                      phone_snapshot=phone, recorded_by=actor_id, idempotency_key=key,
                      received_at=None)
    session.add(payment)
    session.flush()
    return payment, True


def allocate_in_order(session: Session, payment: Payment, invoice_ids: list[int],
                      actor_id: int | None) -> None:
    """Fill the given invoices in order until the payment is used up."""
    for invoice_id in invoice_ids:
        invoice = session.get(Invoice, invoice_id)
        if invoice is None or invoice.customer_id != payment.customer_id:
            raise DomainError("Invoice does not belong to this customer")
        amount = min(billing.unallocated_amount(session, payment.id),
                     billing.invoice_balance(session, invoice_id))
        if amount > ZERO:
            billing.allocate_payment(session, payment.id, invoice_id, amount, actor_id,
                                     f"auto:{payment.id}:{invoice_id}")


def notify_received(session: Session, payment: Payment) -> None:
    notifications.enqueue(session, f"payment:{payment.id}", "PAYMENT_RECEIVED",
                          {"payment_ref": payment.payment_ref, "amount": payment.amount,
                           "currency": payment.currency_code}, customer_id=payment.customer_id)


@atomic
def record_manual(session: Session, customer_id: int, method: str, amount: Decimal, key: str,
                  actor_id: int, reference: str | None, invoice_ids: list[int]) -> Payment:
    if method != "CASH" and not (reference or "").strip():
        raise DomainError("A provider reference is required for non-cash payments")
    payment, created = create_payment(session, customer_id, method, amount, key, actor_id,
                                      (reference or "").strip() or None)
    if created:
        billing.set_payment_status(session, payment.id, "CONFIRMED", actor_id)
        allocate_in_order(session, payment, invoice_ids, actor_id)
        notify_received(session, payment)
    return payment


@atomic
def adjust_invoice(session: Session, invoice_id: int, note_type: str, reason: str,
                   lines: list[tuple[str, Decimal, Decimal, int | None]],
                   actor_id: int) -> AdjustmentNote:
    """lines: (description, amount including tax, tax amount, invoice_line_id)."""
    invoice = lock(session, Invoice, invoice_id)
    if invoice.status != "ISSUED" or note_type not in ("CREDIT", "DEBIT") or not lines:
        raise DomainError("Needs an issued invoice, a note type and lines")
    for _, amount, _, line_id in lines:
        positive_money(amount)
        if line_id is not None:
            line = session.get(InvoiceLine, line_id)
            if line is None or line.invoice_id != invoice_id:
                raise DomainError("Line does not belong to this invoice")
    note = AdjustmentNote(note_ref=next_number(session, "ADJUSTMENT"), note_type=note_type,
                          invoice_id=invoice_id, reason=require_text(reason, "Reason"),
                          total=sum((l[1] for l in lines), ZERO), status="DRAFT",
                          created_by=actor_id)
    session.add(note)
    session.flush()
    session.add_all([AdjustmentNoteLine(adjustment_note_id=note.id, description_snapshot=d,
                                        amount=a, tax_amount=t, invoice_line_id=i)
                     for d, a, t, i in lines])
    session.flush()
    return billing.issue_adjustment_note(session, note.id, actor_id)


def payment_state(session: Session, invoice: Invoice) -> dict:
    """Derived, never stored."""
    balance = billing.invoice_balance(session, invoice.id)
    paid = sum((a.amount for a in session.scalars(select(PaymentAllocation).where(
        PaymentAllocation.invoice_id == invoice.id))), ZERO)
    reversed_any = session.scalar(select(PaymentAllocation.id).where(
        PaymentAllocation.invoice_id == invoice.id,
        PaymentAllocation.refund_id.is_not(None)).limit(1))
    if balance < 0:
        state = "OVERPAID"
    elif balance == 0:
        state = "PAID"
    elif paid > 0:
        state = "PARTIALLY_PAID"
    else:
        state = "REFUNDED" if reversed_any else "UNPAID"
    return {"paid": str(paid), "balance": str(balance), "payment_state": state}
