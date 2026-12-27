"""Request context, copied onto every audit event written during a request."""
from contextvars import ContextVar

from sqlalchemy import event
from sqlalchemy.orm import Session

from app.models import AuditEvent

request_id_var: ContextVar[str | None] = ContextVar("request_id", default=None)
client_ip_var: ContextVar[str | None] = ContextVar("client_ip", default=None)


@event.listens_for(Session, "before_flush")
def _stamp_audit(session, _flush_context, _instances) -> None:
    for row in session.new:
        if isinstance(row, AuditEvent):
            row.request_id = row.request_id or request_id_var.get()
            row.ip_address = row.ip_address or client_ip_var.get()
