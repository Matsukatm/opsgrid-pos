"""Append-only, idempotent Daraja callback log.

Authenticate the request at the API layer before calling this. A logged callback
is not proof of payment until reconciled.
"""
import hashlib
import json
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import MpesaCallback, MpesaCallbackProcessing
from app.services.common import atomic, lock, require_text


def _digest(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def record_callback(session: Session, callback_type: str, provider_key: str,
                    payload: dict[str, Any], source_ip: str | None = None
                    ) -> tuple[MpesaCallback, bool, bool]:
    """Return (row, is_new, payload_conflicts).

    provider_key: CheckoutRequestID for STK results, TransID for C2B.
    """
    event_key = _digest(f"{require_text(callback_type, 'Type')}|{require_text(provider_key, 'Key')}")
    payload_hash = _digest(json.dumps(payload, sort_keys=True, separators=(",", ":")))
    row = MpesaCallback(callback_type=callback_type, event_key=event_key,
                        payload_sha256=payload_hash, payload_json=payload, source_ip=source_ip)
    try:
        with session.begin_nested():
            session.add(row)
    except IntegrityError:
        existing = session.scalar(
            select(MpesaCallback).where(MpesaCallback.event_key == event_key))
        if existing is None:
            raise
        return existing, False, existing.payload_sha256 != payload_hash
    return row, True, False


@atomic
def record_processing(session: Session, callback_id: int, outcome: str,
                      mpesa_transaction_id: int | None = None,
                      error_message: str | None = None) -> MpesaCallbackProcessing:
    lock(session, MpesaCallback, callback_id)
    last = session.scalar(select(func.coalesce(func.max(MpesaCallbackProcessing.attempt_no), 0))
                          .where(MpesaCallbackProcessing.callback_id == callback_id))
    row = MpesaCallbackProcessing(callback_id=callback_id, attempt_no=last + 1,
                                  outcome=outcome, mpesa_transaction_id=mpesa_transaction_id,
                                  error_message=(error_message or "")[:500] or None)
    session.add(row)
    session.flush()
    return row
