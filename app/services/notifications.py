"""Transactional outbox. Business code only enqueues; the worker sends."""
from string import Template
from typing import Any

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db.session import utcnow
from app.models import (CarpetItem, CustomerContactPreference, CustomerPhone, NotificationOutbox,
                        NotificationTemplate)
from app.services.common import DomainError, audit, business_profile, lock

SENSITIVE_TEMPLATES = ("OTP", "PASSWORD_RESET")


def primary_phone(session: Session, customer_id: int) -> str | None:
    return session.scalar(select(CustomerPhone.phone_e164)
                          .where(CustomerPhone.customer_id == customer_id)
                          .order_by(CustomerPhone.is_primary.desc(), CustomerPhone.id).limit(1))


def enqueue(session: Session, event_key: str, template_code: str, payload: dict[str, Any],
            customer_id: int | None = None, phone: str | None = None) -> NotificationOutbox | None:
    """Idempotent on event_key. Returns None when there is no number to send to."""
    recipient = phone or (primary_phone(session, customer_id) if customer_id else None)
    if not recipient:
        return None
    status = "PENDING"
    if customer_id and template_code not in SENSITIVE_TEMPLATES:
        allowed = session.scalar(select(CustomerContactPreference.operational_allowed).where(
            CustomerContactPreference.customer_id == customer_id,
            CustomerContactPreference.channel_code == "SMS"))
        if allowed is False:
            status = "SUPPRESSED"
    body = {"business_name": business_profile(session).business_name,
            **{k: v if isinstance(v, (int, str)) else str(v) for k, v in payload.items()}}
    row = NotificationOutbox(event_key=event_key, customer_id=customer_id, channel_code="SMS",
                             recipient=recipient, template_code=template_code,
                             payload_json=body, status=status, available_at=utcnow())
    try:
        with session.begin_nested():
            session.add(row)
    except IntegrityError:
        return session.scalar(select(NotificationOutbox)
                              .where(NotificationOutbox.event_key == event_key))
    return row


def render(session: Session, outbox: NotificationOutbox) -> str:
    template = session.scalar(select(NotificationTemplate).where(
        NotificationTemplate.template_code == outbox.template_code,
        NotificationTemplate.channel_code == outbox.channel_code,
        NotificationTemplate.language_code == "en", NotificationTemplate.is_active.is_(True)))
    if template is None:
        raise DomainError(f"No active template {outbox.template_code}")
    try:
        return Template(template.body_template).substitute(outbox.payload_json)
    except (KeyError, ValueError) as exc:
        raise DomainError(f"Template {outbox.template_code} cannot be rendered: {exc}") from exc


def mark_ready_notified(session: Session, item_id: int, source: str,
                        actor_id: int | None = None, reason: str | None = None) -> bool:
    """Set once and never moved: retries and later messages cannot restart storage time."""
    item = lock(session, CarpetItem, item_id)
    if item.ready_notified_at is not None or item.ready_at is None:
        return False
    item.ready_notified_at = utcnow()
    audit(session, actor_id, "carpet.ready_notified", "carpet_item", item.id,
          after={"source": source, "at": item.ready_notified_at.isoformat()}, reason=reason)
    session.flush()
    return True
