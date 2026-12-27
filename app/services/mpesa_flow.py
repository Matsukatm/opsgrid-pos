"""STK and C2B reconciliation. A callback is evidence, not proof, until checked here."""
from datetime import timedelta
from decimal import Decimal, InvalidOperation

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.session import utcnow
from app.models import (Invoice, MpesaCallback, MpesaCallbackProcessing, MpesaTransaction,
                        Payment)
from app.services import billing, payments
from app.services.common import DomainError, atomic, audit, lock
from app.services.mpesa import record_processing


def _metadata(callback: dict) -> dict:
    items = callback.get("CallbackMetadata", {}).get("Item", [])
    return {i.get("Name"): i.get("Value") for i in items if isinstance(i, dict)}


def _decimal(value) -> Decimal | None:
    try:
        return Decimal(str(value))
    except InvalidOperation:
        return None


@atomic
def process_callback(session: Session, callback_id: int, verified_code: str | None) -> str:
    """verified_code: result of an STK status query (None if unavailable or not required).
    Safe to repeat."""
    row = lock(session, MpesaCallback, callback_id)
    done = session.scalar(select(MpesaCallbackProcessing.id).where(
        MpesaCallbackProcessing.callback_id == callback_id,
        MpesaCallbackProcessing.outcome.in_(("APPLIED", "DUPLICATE"))).limit(1))
    if done:
        return "DUPLICATE"
    body = row.payload_json.get("Body", {}).get("stkCallback", {})
    checkout = body.get("CheckoutRequestID")
    txn = session.scalar(select(MpesaTransaction)
                         .where(MpesaTransaction.checkout_request_id == checkout)
                         .with_for_update()) if checkout else None
    if txn is None:
        meta = _metadata(body)
        receipt = str(meta.get("MpesaReceiptNumber") or "")[:30]
        amount = _decimal(meta.get("Amount"))
        # Wait before treating it as orphaned: the callback can beat our own STK insert.
        if (str(body.get("ResultCode")) == "0" and receipt and amount and amount > 0
                and row.received_at < utcnow() - timedelta(minutes=2)):
            txn = MpesaTransaction(
                transaction_type="STK", checkout_request_id=checkout, mpesa_receipt_no=receipt,
                amount=amount, phone_e164=str(meta.get("PhoneNumber", ""))[:64],
                reconciliation_status="UNMATCHED")
            session.add(txn)
            session.flush()
            record_processing(session, row.id, "ORPHAN", txn.id)
            return "ORPHAN"
        record_processing(session, row.id, "UNMATCHED")
        return "UNMATCHED"
    if txn.payment_id is None:
        record_processing(session, row.id, "ORPHAN", txn.id)
        return "ORPHAN"
    if txn.reconciliation_status == "MATCHED":
        record_processing(session, row.id, "DUPLICATE", txn.id)
        return "DUPLICATE"
    code = str(body.get("ResultCode"))
    if verified_code is not None and (verified_code == "0") != (code == "0"):
        record_processing(session, row.id, "CONFLICT", txn.id, "Status query disagrees")
        txn.reconciliation_status = "REVIEW"
        return "CONFLICT"
    txn.result_code = int(code) if code.lstrip("-").isdigit() else None
    txn.result_description = str(body.get("ResultDesc", ""))[:500]
    if code != "0":
        txn.reconciliation_status = "FAILED"
        billing.set_payment_status(session, txn.payment_id, "FAILED", None)
        record_processing(session, row.id, "APPLIED", txn.id)
        return "APPLIED"
    meta = _metadata(body)
    receipt = str(meta.get("MpesaReceiptNumber") or "")[:30]
    if not receipt or _decimal(meta.get("Amount")) != txn.amount:
        txn.reconciliation_status = "REVIEW"
        record_processing(session, row.id, "MISMATCH", txn.id, "Amount or receipt mismatch")
        return "MISMATCH"
    txn.mpesa_receipt_no, txn.reconciliation_status = receipt, "MATCHED"
    confirm(session, txn.payment_id, receipt, txn.account_reference)
    record_processing(session, row.id, "APPLIED", txn.id)
    return "APPLIED"


def confirm(session: Session, payment_id: int, receipt: str, account_reference: str | None):
    payment = billing.set_payment_status(session, payment_id, "CONFIRMED", None, receipt)
    invoice = session.scalar(select(Invoice).where(
        Invoice.invoice_ref == account_reference, Invoice.status == "ISSUED",
        Invoice.customer_id == payment.customer_id))
    if invoice:
        payments.allocate_in_order(session, payment, [invoice.id], None)
    payments.notify_received(session, payment)


@atomic
def match_manually(session: Session, transaction_id: int, customer_id: int, actor_id: int,
                   invoice_ids: list[int], reason: str) -> Payment:
    """For money with a receipt number that has no matched payment."""
    txn = lock(session, MpesaTransaction, transaction_id)
    if not txn.mpesa_receipt_no or txn.reconciliation_status == "MATCHED":
        raise DomainError("Only an unmatched, receipted transaction can be matched")
    if txn.payment_id is None:
        payment, _ = payments.create_payment(session, customer_id, "MPESA", txn.amount,
                                             f"mpesa:{txn.mpesa_receipt_no}", actor_id,
                                             txn.mpesa_receipt_no)
        txn.payment_id = payment.id
    payment = billing.set_payment_status(session, txn.payment_id, "CONFIRMED", actor_id,
                                         txn.mpesa_receipt_no)
    if payment.customer_id != customer_id:
        raise DomainError("Transaction is linked to another customer's payment")
    payments.allocate_in_order(session, payment, invoice_ids, actor_id)
    txn.reconciliation_status = "MATCHED"
    audit(session, actor_id, "mpesa.manual_match", "mpesa_transaction", txn.id, reason=reason)
    session.flush()
    return payment
