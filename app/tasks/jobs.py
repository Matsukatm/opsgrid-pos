"""Background work as plain functions. Each unit commits on its own."""
import logging
from datetime import timedelta

from sqlalchemy import func, select

from app.core import context  # noqa: F401
from app.core.app_config import config
from app.db.session import session_scope, utcnow
from app.integrations import daraja, sms
from app.models import (CarpetItem, CarpetOrder, CarpetRelease, MpesaCallback,
                        MpesaCallbackProcessing, NotificationAttempt, NotificationOutbox,
                        StoragePolicySnapshot)
from app.services import notifications, settings
from app.services.common import DomainError
from app.services.mpesa_flow import process_callback
from app.services.storage import accrue, create_snapshot, local_date

log = logging.getLogger("pos.tasks")
LEASE = timedelta(minutes=5)


def dispatch_notifications(batch: int = 20) -> None:
    for _ in range(batch):
        if not _send_one():
            return


def _send_one() -> bool:
    with session_scope() as session:
        row = session.scalar(
            select(NotificationOutbox)
            .where(NotificationOutbox.status == "PENDING",
                   NotificationOutbox.available_at <= utcnow())
            .order_by(NotificationOutbox.available_at)
            .limit(1).with_for_update(skip_locked=True))
        if row is None:
            return False
        number = session.scalar(select(func.coalesce(func.max(NotificationAttempt.attempt_no), 0))
                                .where(NotificationAttempt.outbox_id == row.id)) + 1
        attempt = NotificationAttempt(outbox_id=row.id, attempt_no=number,
                                      provider_name=config().sms_provider, status="SENDING")
        session.add(attempt)
        row.status, row.available_at = "SENDING", utcnow() + LEASE
        try:
            message = notifications.render(session, row)
        except DomainError as exc:
            _fail(session, row, attempt, "TEMPLATE", str(exc), ambiguous=False, permanent=False)
            return True
        session.flush()
        outbox_id, attempt_id, recipient = row.id, attempt.id, row.recipient
    # The claim is committed before the network call, so a crash cannot cause a silent resend.
    error = None
    try:
        provider, message_id = sms.send(recipient, message)
    except sms.SendError as exc:
        error = exc
    with session_scope() as session:
        row = session.get(NotificationOutbox, outbox_id, with_for_update=True)
        attempt = session.get(NotificationAttempt, attempt_id)
        if error:
            _fail(session, row, attempt, error.code, str(error), error.ambiguous, error.permanent)
            return True
        attempt.status, attempt.provider_name = "ACCEPTED", provider
        attempt.provider_message_id = message_id
        row.status = "SENT"
        _scrub(row)
        if (row.template_code == "CARPET_READY"
                and _trigger(session) == "ACCEPTED"):
            notifications.mark_ready_notified(session, int(row.payload_json["carpet_item_id"]),
                                              f"sms-accepted:{message_id}")
    return True


def _trigger(session) -> str | None:
    try:
        return settings.get(session, "notification.ready_clock_trigger")
    except DomainError:
        log.warning("notification.ready_clock_trigger not set; ready time not recorded")
        return None


def _scrub(row: NotificationOutbox) -> None:
    if row.template_code in notifications.SENSITIVE_TEMPLATES:
        row.payload_json = {"scrubbed": True}


def _fail(session, row, attempt, code: str, message: str, ambiguous: bool, permanent: bool):
    attempt.status = "UNKNOWN" if ambiguous else "FAILED"
    attempt.error_code, attempt.error_message = code[:50], message[:500]
    log.warning("sms outbox=%s attempt=%s failed code=%s", row.id, attempt.attempt_no, code)
    if ambiguous:
        row.status = "UNKNOWN"  # manual decision; an automatic resend could duplicate
    elif permanent or attempt.attempt_no >= settings.get(session, "notification.max_attempts"):
        row.status = "DEAD"
        _scrub(row)
    else:
        row.status = "PENDING"
        row.available_at = utcnow() + timedelta(minutes=min(2 ** attempt.attempt_no, 240))


def recover_stale_sends() -> None:
    with session_scope() as session:
        for row in session.scalars(select(NotificationOutbox).where(
                NotificationOutbox.status == "SENDING",
                NotificationOutbox.available_at <= utcnow()).with_for_update(skip_locked=True)):
            row.status = "UNKNOWN"
            for attempt in session.scalars(select(NotificationAttempt).where(
                    NotificationAttempt.outbox_id == row.id,
                    NotificationAttempt.status == "SENDING")):
                attempt.status, attempt.error_code = "UNKNOWN", "LEASE_EXPIRED"


def run_storage() -> None:
    """Snapshot and accrue for every unreleased ready carpet. Repeat-safe."""
    with session_scope() as session:
        item_ids = list(session.scalars(select(CarpetItem.id).where(
            CarpetItem.item_status == "READY", CarpetItem.released_at.is_(None))))
    for item_id in item_ids:
        try:
            with session_scope() as session:
                item = session.get(CarpetItem, item_id)
                clock = settings.get(session, "storage.clock_event")
                if clock == "NOTIFIED" and item.ready_notified_at is None:
                    continue  # no recorded notification, so no storage clock
                snapshot = create_snapshot(session, item_id)
                accrue(session, snapshot.id)
        except Exception:  # one bad record must not stop the run
            log.exception("storage run failed for carpet item %s", item_id)


def storage_reminders() -> None:
    with session_scope() as session:
        days = settings.get(session, "notification.storage_reminder_days_before")
        rows = session.execute(
            select(StoragePolicySnapshot, CarpetItem, CarpetOrder)
            .join(CarpetOrder, CarpetOrder.id == StoragePolicySnapshot.carpet_order_id)
            .join(CarpetItem, CarpetItem.carpet_order_id == CarpetOrder.id)
            .where((StoragePolicySnapshot.carpet_item_id == CarpetItem.id)
                   | (StoragePolicySnapshot.carpet_item_id.is_(None)),
                   CarpetItem.released_at.is_(None), CarpetItem.item_status == "READY",
                   ~select(CarpetRelease.id).where(
                       CarpetRelease.carpet_item_id == CarpetItem.id,
                       CarpetRelease.voided_at.is_(None)).exists())).all()
        for snapshot, item, order in rows:
            today = local_date(utcnow(), snapshot.timezone_snapshot)
            left = (snapshot.grace_end_local_date - today).days
            if left in days:
                code, key = "STORAGE_REMINDER", f"storage.reminder:{snapshot.id}:{left}"
            elif today == snapshot.accrual_start_local_date:
                code, key = "STORAGE_OVERDUE", f"storage.overdue:{snapshot.id}"
            else:
                continue
            notifications.enqueue(session, key, code, {
                "order_ref": order.order_ref, "grace_end": snapshot.grace_end_local_date,
                "daily_fee": snapshot.daily_fee_snapshot}, customer_id=order.customer_id)


def handle_callback(callback_id: int) -> str:
    """Query Daraja outside any transaction, then apply."""
    with session_scope() as session:
        payload = session.get(MpesaCallback, callback_id).payload_json
    verified = None
    checkout = payload.get("Body", {}).get("stkCallback", {}).get("CheckoutRequestID")
    if config().mpesa_verify_with_query and checkout:
        verified = daraja.stk_query(checkout)
        if verified is None:
            return "PENDING_VERIFICATION"
    with session_scope() as session:
        return process_callback(session, callback_id, verified)


def reconcile_mpesa() -> None:
    with session_scope() as session:
        settled = select(MpesaCallbackProcessing.callback_id).where(
            MpesaCallbackProcessing.outcome.in_(("APPLIED", "DUPLICATE", "CONFLICT", "MISMATCH", "ORPHAN")))
        ids = list(session.scalars(select(MpesaCallback.id).where(
            MpesaCallback.callback_type == "STK", MpesaCallback.id.not_in(settled),
            MpesaCallback.received_at >= utcnow() - timedelta(days=3))))
    for callback_id in ids:
        try:
            handle_callback(callback_id)
        except Exception:
            log.exception("reconciliation failed for callback %s", callback_id)
