"""SMS delivery reports."""
from datetime import timedelta
from urllib.parse import parse_qs

from fastapi import Depends, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.common import get_db, router
from app.core import security
from app.core.app_config import config
from app.core.errors import ApiError
from app.db.session import utcnow
from app.models import NotificationAttempt, NotificationOutbox
from app.services import notifications, settings
from app.services.common import DomainError

webhooks = router("/webhooks", "webhooks")


@webhooks.post("/sms/{token}/delivery")
async def delivery_report(token: str, request: Request, db: Session = Depends(get_db)):
    if not security.constant_equal(token, config().sms_webhook_token):
        raise ApiError(404, "not_found", "Not found")
    raw = await request.body()
    if len(raw) > 10_000:
        raise ApiError(413, "too_large", "Too large")
    form = {k: v[0] for k, v in parse_qs(raw.decode("utf-8", "replace")).items()}
    attempt = db.scalar(select(NotificationAttempt).where(
        NotificationAttempt.provider_message_id == form.get("id", "")).limit(1))
    if attempt is None:
        return {"status": "ignored"}
    outbox = db.get(NotificationOutbox, attempt.outbox_id, with_for_update=True)
    status = form.get("status", "")
    if status == "Success":
        attempt.status = "DELIVERED"
        attempt.delivered_at = attempt.delivered_at or utcnow()
        outbox.status = "DELIVERED"
        try:
            trigger = settings.get(db, "notification.ready_clock_trigger")
        except DomainError:
            trigger = None
        if trigger == "DELIVERED" and outbox.template_code == "CARPET_READY":
            notifications.mark_ready_notified(
                db, int(outbox.payload_json["carpet_item_id"]), f"sms-delivered:{form['id']}")
    elif status in ("Failed", "Rejected") and attempt.status != "DELIVERED":
        attempt.status = "FAILED"
        attempt.error_code = (form.get("failureReason") or status)[:50]
        # Confirmed non-delivery: retry with backoff. A recorded ready time is not changed.
        try:
            maximum = settings.get(db, "notification.max_attempts")
        except DomainError:
            maximum = 5
        if (attempt.attempt_no < maximum and outbox.status in ("SENT", "UNKNOWN")
                and outbox.template_code not in notifications.SENSITIVE_TEMPLATES):
            outbox.status = "PENDING"
            outbox.available_at = utcnow() + timedelta(minutes=min(2 ** attempt.attempt_no, 240))
        elif outbox.status != "PENDING":
            outbox.status = "DEAD"
    return {"status": "ok"}
