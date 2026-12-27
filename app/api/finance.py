"""Invoices, payments, allocations, refunds and M-Pesa."""
from decimal import Decimal
from typing import Annotated

from fastapi import Depends, Request
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.common import (client_ip, fetch, get_db, page, phone_e164, require, router, row,
                            rows)
from app.core import security
from app.core.app_config import config
from app.core.errors import ApiError
from app.core.ratelimit import limit
from app.integrations import daraja
from app.models import (AdjustmentNote, Customer, Invoice, InvoiceLine, InvoiceSource,
                        MpesaTransaction, Payment, PaymentAllocation, Refund,
                        User)
from app.services import billing, mpesa_flow, payments
from app.services.common import DomainError, business_profile
from app.services.mpesa import record_callback
from app.tasks import jobs

invoices = router("/invoices", "finance")
pay = router("/payments", "finance")
mpesa = router("/mpesa", "mpesa")
reader = require("payment.record", "invoice.issue", "report.view")
cashier = require("payment.record")
Money = Annotated[Decimal, Field(gt=0, max_digits=12, decimal_places=2)]


class PaymentIn(BaseModel):
    customer_id: int
    method: str = Field(pattern="^(CASH|MPESA|BANK|CARD)$")
    amount: Money
    idempotency_key: str = Field(min_length=8, max_length=90)
    provider_reference: str | None = Field(None, max_length=100)
    invoice_ids: list[int] = []


class AllocationIn(BaseModel):
    invoice_id: int
    amount: Money
    idempotency_key: str = Field(min_length=8, max_length=90)


class ReversalIn(BaseModel):
    amount: Money
    reason: str = Field(min_length=3, max_length=500)
    idempotency_key: str = Field(min_length=8, max_length=90)


class Reversal(BaseModel):
    allocation_id: int
    amount: Money


class RefundIn(BaseModel):
    amount: Money
    reason: str = Field(min_length=3, max_length=500)
    idempotency_key: str = Field(min_length=8, max_length=90)
    refund_type: str = Field("REFUND", pattern="^(REFUND|CHARGEBACK|PROVIDER_REVERSAL)$")
    reversals: list[Reversal] = []


class RefundStatus(BaseModel):
    status: str = Field(pattern="^(APPROVED|REJECTED|COMPLETED|FAILED)$")
    provider_reference: str | None = Field(None, max_length=100)


class NoteLine(BaseModel):
    description: str = Field(min_length=1, max_length=255)
    amount: Money
    tax_amount: Decimal = Field(Decimal("0.00"), ge=0, max_digits=12, decimal_places=2)
    invoice_line_id: int | None = None


class NoteIn(BaseModel):
    note_type: str = Field(pattern="^(CREDIT|DEBIT)$")
    reason: str = Field(min_length=3, max_length=500)
    lines: list[NoteLine] = Field(min_length=1)


class StkIn(BaseModel):
    invoice_id: int
    phone: str
    amount: Money
    idempotency_key: str = Field(min_length=8, max_length=90)


class MatchIn(BaseModel):
    customer_id: int
    invoice_ids: list[int] = []
    reason: str = Field(min_length=3, max_length=500)


def _child(db: Session, model, column, identity) -> list[dict]:
    return rows(db.scalars(select(model).where(column == identity).order_by(model.id)))


@invoices.get("")
def list_invoices(customer_id: int | None = None, page_no: int = 1,
                  db: Session = Depends(get_db), _: User = Depends(reader)):
    query = select(Invoice).order_by(Invoice.id.desc())
    if customer_id:
        query = query.where(Invoice.customer_id == customer_id)
    return page(db, query, page_no)


@invoices.get("/{invoice_id}")
def invoice_detail(invoice_id: int, db: Session = Depends(get_db), _: User = Depends(reader)):
    found = fetch(db, Invoice, invoice_id)
    return {**row(found), **(payments.payment_state(db, found) if found.status == "ISSUED" else {}),
            "lines": _child(db, InvoiceLine, InvoiceLine.invoice_id, invoice_id),
            "sources": _child(db, InvoiceSource, InvoiceSource.invoice_id, invoice_id),
            "adjustments": _child(db, AdjustmentNote, AdjustmentNote.invoice_id, invoice_id),
            "allocations": _child(db, PaymentAllocation, PaymentAllocation.invoice_id, invoice_id)}


@invoices.post("/{invoice_id}/adjustments", status_code=201)
def adjust(invoice_id: int, body: NoteIn, db: Session = Depends(get_db),
           actor: User = Depends(require("adjustment.issue"))):
    fetch(db, Invoice, invoice_id)
    lines = [(l.description, l.amount, l.tax_amount, l.invoice_line_id) for l in body.lines]
    return row(payments.adjust_invoice(db, invoice_id, body.note_type, body.reason, lines,
                                       actor.id))


@pay.get("")
def list_payments(customer_id: int | None = None, page_no: int = 1,
                  db: Session = Depends(get_db), _: User = Depends(reader)):
    query = select(Payment).order_by(Payment.id.desc())
    if customer_id:
        query = query.where(Payment.customer_id == customer_id)
    return page(db, query, page_no)


@pay.post("", status_code=201)
def record(body: PaymentIn, db: Session = Depends(get_db), actor: User = Depends(cashier)):
    return row(payments.record_manual(
        db, body.customer_id, body.method, body.amount, body.idempotency_key, actor.id,
        body.provider_reference, body.invoice_ids))


@pay.get("/{payment_id}/receipt")
def receipt(payment_id: int, db: Session = Depends(get_db), _: User = Depends(reader)):
    """payment_ref is the receipt number. The frontend renders and prints this data."""
    found = fetch(db, Payment, payment_id)
    if found.payment_status != "CONFIRMED":
        raise DomainError("No receipt for an unconfirmed payment")
    profile = business_profile(db)
    allocations = db.execute(
        select(Invoice, PaymentAllocation.amount)
        .join(PaymentAllocation, PaymentAllocation.invoice_id == Invoice.id)
        .where(PaymentAllocation.payment_id == payment_id)).all()
    return {"business": row(profile), "payment": row(found),
            "customer": row(fetch(db, Customer, found.customer_id)),
            "applied": [{"invoice_ref": i.invoice_ref, "amount": str(a),
                         "balance_now": str(billing.invoice_balance(db, i.id))}
                        for i, a in allocations],
            "refunds": _child(db, Refund, Refund.payment_id, payment_id),
            "unallocated": str(billing.unallocated_amount(db, payment_id))}


@pay.post("/{payment_id}/allocations", status_code=201)
def allocate(payment_id: int, body: AllocationIn, db: Session = Depends(get_db),
             actor: User = Depends(cashier)):
    payment = fetch(db, Payment, payment_id)
    if fetch(db, Invoice, body.invoice_id).customer_id != payment.customer_id:
        raise DomainError("Invoice belongs to another customer")
    return row(billing.allocate_payment(db, payment_id, body.invoice_id, body.amount, actor.id,
                                        body.idempotency_key))


@pay.post("/allocations/{allocation_id}/reverse", status_code=201)
def reverse(allocation_id: int, body: ReversalIn, db: Session = Depends(get_db),
            actor: User = Depends(require("payment.reverse"))):
    return row(billing.reverse_allocation(db, allocation_id, body.amount, actor.id, body.reason,
                                          body.idempotency_key))


@pay.post("/{payment_id}/refunds", status_code=201)
def refund(payment_id: int, body: RefundIn, db: Session = Depends(get_db),
           actor: User = Depends(require("payment.reverse"))):
    fetch(db, Payment, payment_id)
    return row(billing.request_refund(
        db, payment_id, body.amount, actor.id, body.reason, body.idempotency_key,
        body.refund_type, tuple((r.allocation_id, r.amount) for r in body.reversals)))


@pay.post("/refunds/{refund_id}/status")
def refund_status(refund_id: int, body: RefundStatus, db: Session = Depends(get_db),
                  actor: User = Depends(require("refund.approve"))):
    fetch(db, Refund, refund_id)
    return row(billing.set_refund_status(db, refund_id, body.status, actor.id,
                                         body.provider_reference))


@mpesa.post("/stk-push", status_code=202)
def stk(body: StkIn, db: Session = Depends(get_db), actor: User = Depends(cashier)):
    limit("stk", body.phone, 5, 600)
    invoice = fetch(db, Invoice, body.invoice_id)
    phone = phone_e164(body.phone)
    balance = billing.invoice_balance(db, invoice.id)
    if body.amount > balance or body.amount != body.amount.to_integral_value():
        raise DomainError("Amount must be whole shillings and not exceed the balance")
    cfg = config()
    if not (cfg.mpesa_callback_base_url and cfg.mpesa_callback_token):
        raise DomainError("M-Pesa callbacks are not configured")
    payment, created = payments.create_payment(
        db, invoice.customer_id, "MPESA", body.amount, body.idempotency_key, actor.id,
        phone=phone)
    if not created:
        return {"payment": row(payment), "note": "Already initiated"}
    db.commit()  # keep the attempt even if the provider call fails
    try:
        data = daraja.stk_push(phone, body.amount, invoice.invoice_ref)
    except daraja.DarajaError as exc:
        if not exc.ambiguous:
            billing.set_payment_status(db, payment.id, "FAILED", actor.id)
        db.commit()
        raise ApiError(502, "mpesa_error", str(exc)) from exc
    db.add(MpesaTransaction(
        payment_id=payment.id, transaction_type="STK", phone_e164=phone, amount=body.amount,
        merchant_request_id=data.get("MerchantRequestID"),
        checkout_request_id=data.get("CheckoutRequestID"),
        account_reference=invoice.invoice_ref, reconciliation_status="PENDING"))
    db.flush()
    return {"payment": row(payment), "note": "Ask the customer to enter their PIN"}


def _authentic(request: Request, token: str) -> None:
    cfg = config()
    if not security.constant_equal(token, cfg.mpesa_callback_token) or (
            cfg.mpesa_allowed_ips and client_ip(request) not in cfg.mpesa_allowed_ips):
        raise ApiError(404, "not_found", "Not found")


ACK = {"ResultCode": 0, "ResultDesc": "Accepted"}


@mpesa.post("/callback/{token}/stk")
def stk_callback(token: str, payload: dict, request: Request, db: Session = Depends(get_db)):
    _authentic(request, token)
    checkout = payload.get("Body", {}).get("stkCallback", {}).get("CheckoutRequestID")
    if not checkout:
        raise ApiError(400, "bad_callback", "Missing CheckoutRequestID")
    callback, _, _ = record_callback(db, "STK", str(checkout), payload, client_ip(request))
    db.commit()  # evidence is durable before processing
    try:
        jobs.handle_callback(callback.id)
    except Exception:  # the worker retries
        import logging
        logging.getLogger("pos").exception("callback %s deferred", callback.id)
    return ACK


@mpesa.post("/callback/{token}/c2b")
def c2b_callback(token: str, payload: dict, request: Request, db: Session = Depends(get_db)):
    """Paybill/till money. Always held UNMATCHED for staff to verify and match."""
    _authentic(request, token)
    receipt_no = str(payload.get("TransID") or "")[:30]
    try:
        amount = Decimal(str(payload.get("TransAmount")))
    except ArithmeticError as exc:
        raise ApiError(400, "bad_callback", "Invalid amount") from exc
    if not receipt_no or amount <= 0:
        raise ApiError(400, "bad_callback", "Invalid callback")
    _, new, _ = record_callback(db, "C2B", receipt_no, payload, client_ip(request))
    if new and not db.scalar(select(MpesaTransaction.id).where(
            MpesaTransaction.mpesa_receipt_no == receipt_no)):
        db.add(MpesaTransaction(
            transaction_type="C2B", mpesa_receipt_no=receipt_no, amount=amount,
            phone_e164=str(payload.get("MSISDN", ""))[:64],
            account_reference=str(payload.get("BillRefNumber", ""))[:100],
            reconciliation_status="UNMATCHED"))
    return ACK


@mpesa.get("/transactions")
def transactions(status: str | None = None, page_no: int = 1, db: Session = Depends(get_db),
                 _: User = Depends(reader)):
    query = select(MpesaTransaction).order_by(MpesaTransaction.id.desc())
    if status:
        query = query.where(MpesaTransaction.reconciliation_status == status)
    return page(db, query, page_no)


@mpesa.post("/transactions/{transaction_id}/match")
def match(transaction_id: int, body: MatchIn, db: Session = Depends(get_db),
          actor: User = Depends(require("payment.reverse"))):
    fetch(db, MpesaTransaction, transaction_id)
    return row(mpesa_flow.match_manually(db, transaction_id, body.customer_id, actor.id,
                                         body.invoice_ids, body.reason))
