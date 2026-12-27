"""Notifications, audit trail, reports and CSV export."""
import csv
import io
from datetime import date, datetime, time, timedelta, timezone

from fastapi import Depends
from fastapi.responses import Response
from pydantic import BaseModel, Field
from sqlalchemy import case, func, select
from sqlalchemy.orm import Session

from app.api.common import fetch, get_db, page, require, router, row, rows, value
from app.db.session import utcnow
from app.models import (AuditEvent, CarpetItem, CarpetOrder, CarWashBooking, Invoice,
                        InvoiceLine, InvoiceSource, JobAssignment, NotificationAttempt,
                        NotificationOutbox, NotificationTemplate, Payment, PickupRequest,
                        ServiceJob, StorageAccrual, User)
from app.services import notifications
from app.services.billing import invoice_balance
from app.services.common import ZERO, DomainError, audit, business_zone, lock

messages = router("/notifications", "notifications")
reports = router("/reports", "reports")
audit_api = router("/audit-events", "audit")
notify_admin = require("notification.manage")
viewer = require("report.view")


class TemplateIn(BaseModel):
    body_template: str = Field(min_length=1, max_length=1000)
    is_active: bool = True


class ManualNotice(BaseModel):
    reason: str = Field(min_length=10, max_length=500)


@messages.get("")
def outbox(status: str | None = None, page_no: int = 1, db: Session = Depends(get_db),
           _: User = Depends(notify_admin)):
    query = select(NotificationOutbox).order_by(NotificationOutbox.id.desc())
    if status:
        query = query.where(NotificationOutbox.status == status)
    result = page(db, query, page_no)
    for item in result["items"]:
        if item["template_code"] in notifications.SENSITIVE_TEMPLATES:
            item.pop("payload_json")
    return result


@messages.get("/{outbox_id}/attempts")
def attempts(outbox_id: int, db: Session = Depends(get_db), _: User = Depends(notify_admin)):
    return rows(db.scalars(select(NotificationAttempt)
                           .where(NotificationAttempt.outbox_id == outbox_id)
                           .order_by(NotificationAttempt.attempt_no)))


@messages.post("/{outbox_id}/retry")
def retry(outbox_id: int, db: Session = Depends(get_db), actor: User = Depends(notify_admin)):
    """For UNKNOWN rows check the provider first: a retry may duplicate the message."""
    fetch(db, NotificationOutbox, outbox_id)
    found = lock(db, NotificationOutbox, outbox_id)
    if found.status not in ("DEAD", "UNKNOWN") or found.template_code in (
            notifications.SENSITIVE_TEMPLATES):
        raise DomainError("This message cannot be retried")
    found.status, found.available_at = "PENDING", utcnow()
    audit(db, actor.id, "notification.retry", "notification_outbox", outbox_id)
    db.flush()
    return row(found)


@messages.post("/ready-confirmations/{item_id}")
def confirm_ready(item_id: int, body: ManualNotice, db: Session = Depends(get_db),
                  actor: User = Depends(notify_admin)):
    """Staff told the customer another way. Recorded once, audited."""
    fetch(db, CarpetItem, item_id)
    if not notifications.mark_ready_notified(db, item_id, "manual", actor.id, body.reason):
        raise DomainError("Carpet is not ready or was already notified")
    return row(db.get(CarpetItem, item_id))


@messages.get("/templates")
def templates(db: Session = Depends(get_db), _: User = Depends(notify_admin)):
    return rows(db.scalars(select(NotificationTemplate)))


@messages.put("/templates/{template_id}")
def change_template(template_id: int, body: TemplateIn, db: Session = Depends(get_db),
                    actor: User = Depends(notify_admin)):
    found = fetch(db, NotificationTemplate, template_id)
    before = {"body": found.body_template, "active": found.is_active}
    found.body_template, found.is_active = body.body_template, body.is_active
    audit(db, actor.id, "template.update", "notification_template", template_id, before=before,
          after=body.model_dump())
    db.flush()
    db.refresh(found)
    return row(found)


@audit_api.get("")
def events(entity_type: str | None = None, entity_id: int | None = None, page_no: int = 1,
           db: Session = Depends(get_db), _: User = Depends(require("audit.view"))):
    query = select(AuditEvent).order_by(AuditEvent.id.desc())
    if entity_type:
        query = query.where(AuditEvent.entity_type == entity_type)
    if entity_id:
        query = query.where(AuditEvent.entity_id == entity_id)
    return page(db, query, page_no)


def _range(db: Session, start: date, end: date) -> tuple[datetime, datetime]:
    """Inclusive local dates to a half-open naive-UTC interval."""
    if end < start or (end - start).days > 366:
        raise DomainError("Choose a range of at most one year")
    zone = business_zone(db)

    def utc(day: date) -> datetime:
        local = datetime.combine(day, time.min, zone)
        return local.astimezone(timezone.utc).replace(tzinfo=None)

    return utc(start), utc(end + timedelta(days=1))


def _revenue(db: Session, low: datetime, high: datetime) -> list[dict]:
    """Invoiced value by day and module (before adjustment notes)."""
    zone = business_zone(db)
    module = case((InvoiceSource.carpet_order_id.is_not(None), "CARPET"), else_="CAR_WASH")
    first = select(func.min(InvoiceSource.id)).group_by(InvoiceSource.invoice_id)
    found = db.execute(
        select(Invoice.issued_at, Invoice.total, module)
        .join(InvoiceSource, InvoiceSource.invoice_id == Invoice.id)
        .where(InvoiceSource.id.in_(first), Invoice.status == "ISSUED",
               Invoice.issued_at >= low, Invoice.issued_at < high)).all()
    totals: dict = {}
    for issued, total, name in found:
        day = issued.replace(tzinfo=timezone.utc).astimezone(zone).date().isoformat()
        totals[(day, name)] = totals.get((day, name), ZERO) + total
    return [{"date": d, "module": m, "invoiced": str(t)} for (d, m), t in sorted(totals.items())]


def _payments(db: Session, low: datetime, high: datetime) -> list[dict]:
    found = db.execute(select(Payment.payment_method, func.count(), func.sum(Payment.amount))
                       .where(Payment.payment_status == "CONFIRMED",
                              Payment.received_at >= low, Payment.received_at < high)
                       .group_by(Payment.payment_method)).all()
    return [{"method": m, "count": c, "total": value(t)} for m, c, t in found]


def _services(db: Session, low: datetime, high: datetime) -> list[dict]:
    found = db.execute(
        select(InvoiceLine.service_id, func.min(InvoiceLine.description_snapshot),
               func.count(), func.sum(InvoiceLine.line_total))
        .join(Invoice, Invoice.id == InvoiceLine.invoice_id)
        .where(Invoice.status == "ISSUED", Invoice.issued_at >= low, Invoice.issued_at < high,
               InvoiceLine.service_id.is_not(None))
        .group_by(InvoiceLine.service_id).order_by(func.count().desc())).all()
    return [{"service_id": i, "example": d, "lines": c, "total": value(t)}
            for i, d, c, t in found]


def _outstanding(db: Session, low: datetime, high: datetime) -> list[dict]:
    result = []
    for invoice in db.scalars(select(Invoice).where(
            Invoice.status == "ISSUED", Invoice.issued_at >= low, Invoice.issued_at < high)):
        balance = invoice_balance(db, invoice.id)
        if balance > 0:
            result.append({"invoice_ref": invoice.invoice_ref, "customer_id": invoice.customer_id,
                           "total": str(invoice.total), "balance": str(balance)})
    return result


def _storage(db: Session, low: datetime, high: datetime) -> list[dict]:
    zone = business_zone(db)
    first, after = (m.replace(tzinfo=timezone.utc).astimezone(zone).date() for m in (low, high))
    found = db.execute(select(StorageAccrual.billing_date, func.sum(StorageAccrual.amount))
                       .where(StorageAccrual.billing_date >= first,
                              StorageAccrual.billing_date < after)
                       .group_by(StorageAccrual.billing_date)).all()
    return [{"date": d.isoformat(), "accrued": value(t)} for d, t in found]


def _staff(db: Session, low: datetime, high: datetime) -> list[dict]:
    found = db.execute(select(JobAssignment.user_id, func.count(JobAssignment.service_job_id))
                       .where(JobAssignment.assigned_at >= low, JobAssignment.assigned_at < high)
                       .group_by(JobAssignment.user_id)).all()
    return [{"user_id": u, "car_wash_assignments": c} for u, c in found]


REPORTS = {"revenue": _revenue, "payments": _payments, "services": _services,
           "outstanding": _outstanding, "storage": _storage, "staff": _staff}


@reports.get("/dashboard")
def dashboard(db: Session = Depends(get_db), _: User = Depends(viewer)):
    def counts(column):
        return dict(db.execute(select(column, func.count()).group_by(column)).all())

    repeat = select(CarpetOrder.customer_id).group_by(CarpetOrder.customer_id).having(
        func.count() > 1).subquery()
    turnaround = db.execute(select(CarpetItem.created_at, CarpetItem.ready_at)
                            .where(CarpetItem.ready_at >= utcnow() - timedelta(days=30))).all()
    hours = [(ready - made).total_seconds() / 3600 for made, ready in turnaround]
    average = db.scalar(select(func.avg(Invoice.total)).where(Invoice.status == "ISSUED"))
    return {"carpet_items": counts(CarpetItem.item_status),
            "pickup_requests": counts(PickupRequest.status),
            "bookings": counts(CarWashBooking.status),
            "service_jobs": counts(ServiceJob.job_status),
            "repeat_carpet_customers": db.scalar(select(func.count()).select_from(repeat)),
            "average_invoice": None if average is None else str(round(average, 2)),
            "carpet_turnaround_hours_30d": round(sum(hours) / len(hours), 1) if hours else None}


@reports.get("/{name}")
def report(name: str, start: date, end: date, format: str = "json",
           db: Session = Depends(get_db), actor: User = Depends(viewer)):
    if name not in REPORTS:
        raise DomainError("Unknown report: " + ", ".join(REPORTS))
    data = REPORTS[name](db, *_range(db, start, end))
    if format != "csv":
        return data
    buffer = io.StringIO()
    if data:
        writer = csv.DictWriter(buffer, fieldnames=list(data[0]))
        writer.writeheader()
        for line in data:  # neutralise spreadsheet formulas
            writer.writerow({k: f"'{v}" if str(v).startswith(("=", "+", "@")) else v
                             for k, v in line.items()})
    audit(db, actor.id, "report.export", "user", actor.id, after={"report": name})
    return Response(buffer.getvalue(), media_type="text/csv", headers={
        "Content-Disposition": f'attachment; filename="{name}-{start}-{end}.csv"'})
