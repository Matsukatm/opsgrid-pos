"""Carpet orders, quotations, invoicing, quality and status derivation."""
from dataclasses import dataclass
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db.session import utcnow
from app.models import (CarpetItem, CarpetItemService, CarpetMeasurement, CarpetOrder, Invoice,
                        InvoiceLine, InvoiceSource, QualityCheck, Quotation, QuotationLine,
                        Service, StoragePolicySnapshot)
from app.services import notifications, settings, workflow
from app.services.billing import issue_invoice
from app.services.common import (ZERO, DomainError, atomic, audit, business_profile,
                                 has_permission, lock, require_text)
from app.services.numbering import next_number
from app.services.pricing import (billable_area, header_totals, line_amounts, price_for,
                                  tax_rate_for)

DEFAULT_TRANSITIONS = {
    "AWAITING_MEASUREMENT": ["AWAITING_CONDITION", "CANCELLED"],
    "AWAITING_CONDITION": ["QUOTED", "CANCELLED"],
    "QUOTED": ["AWAITING_APPROVAL", "QUEUED", "CANCELLED"],
    "AWAITING_APPROVAL": ["QUEUED", "CANCELLED"],
    "QUEUED": ["CLEANING", "CANCELLED"],
    "CLEANING": ["INSPECTION", "CANCELLED"],
    "INSPECTION": ["READY", "RECLEAN"],
    "RECLEAN": ["CLEANING"],
    "READY": ["RECLEAN"],
}


def refresh_order_status(session: Session, order_id: int) -> None:
    order = lock(session, CarpetOrder, order_id)
    statuses = set(session.scalars(select(CarpetItem.item_status)
                                   .where(CarpetItem.carpet_order_id == order_id)))
    live = statuses - {"CANCELLED"}
    if statuses and not live:
        status = "CANCELLED"
    elif live == {"RELEASED"}:
        status = "COMPLETED"
    elif "RELEASED" in live:
        status = "PARTIALLY_RELEASED"
    elif live == {"READY"}:
        status = "READY"
    elif live & {"CLEANING", "INSPECTION", "RECLEAN", "READY"}:
        status = "IN_PROGRESS"
    else:
        status = "OPEN"
    order.order_status = status
    session.flush()


def add_item(session: Session, order: CarpetOrder, description: str | None,
             service_ids: list[int], actor_id: int) -> CarpetItem:
    item = CarpetItem(item_ref=next_number(session, "ITEM"), carpet_order_id=order.id,
                      description=description, item_status="AWAITING_MEASUREMENT")
    session.add(item)
    session.flush()
    for service_id in set(service_ids):
        add_item_service(session, item.id, service_id, actor_id)
    return item


def add_item_service(session: Session, item_id: int, service_id: int,
                     actor_id: int) -> CarpetItemService:
    service = session.get(Service, service_id)
    if service is None or not service.is_active or service.module_code != "CARPET":
        raise DomainError("Not an active carpet service")
    row = session.scalar(select(CarpetItemService).where(
        CarpetItemService.carpet_item_id == item_id,
        CarpetItemService.service_id == service_id))
    if row:
        row.status = "ACTIVE"
    else:
        row = CarpetItemService(carpet_item_id=item_id, service_id=service_id,
                                service_name_snapshot=service.name, added_by=actor_id)
        session.add(row)
    session.flush()
    return row


@atomic
def create_order(session: Session, customer_id: int, actor_id: int, source_code: str,
                 fulfillment_method: str, items: list[tuple[str | None, list[int]]],
                 pickup_request_id: int | None = None, notes: str | None = None) -> CarpetOrder:
    order = CarpetOrder(order_ref=next_number(session, "ORDER"), customer_id=customer_id,
                        source_code=source_code, fulfillment_method=fulfillment_method,
                        pickup_request_id=pickup_request_id, order_status="OPEN", notes=notes,
                        received_at=None if pickup_request_id else utcnow(), created_by=actor_id)
    session.add(order)
    session.flush()
    for description, service_ids in items:
        add_item(session, order, description, service_ids, actor_id)
    return order


@atomic
def transition(session: Session, item_id: int, to_status: str, actor_id: int,
               reason: str | None = None, waive_evidence: bool = False) -> CarpetItem:
    item = session.get(CarpetItem, item_id)
    if item is None:
        raise DomainError("Item not found")
    lock(session, CarpetOrder, item.carpet_order_id)
    item = lock(session, CarpetItem, item_id)
    if item.item_status == to_status:
        return item
    if to_status == "RELEASED":
        raise DomainError("Use the release workflow")
    table = DEFAULT_TRANSITIONS
    try:
        table = settings.get(session, "carpet.status_transitions")
    except DomainError:
        pass  # not overridden
    correcting = to_status not in table.get(item.item_status, [])
    if correcting:
        if item.item_status == "RELEASED":
            raise DomainError("Void the release first")
        if not (reason and reason.strip() and has_permission(session, actor_id,
                                                             "carpet.status_override")):
            raise DomainError(f"{item.item_status} to {to_status} is not allowed")
        audit(session, actor_id, "carpet.status_override", "carpet_item", item.id,
              before={"status": item.item_status}, after={"status": to_status}, reason=reason)
    if item.item_status == "READY" and session.scalar(
            select(StoragePolicySnapshot.id).where(
                StoragePolicySnapshot.carpet_order_id == item.carpet_order_id,
                (StoragePolicySnapshot.carpet_item_id == item.id)
                | (StoragePolicySnapshot.carpet_item_id.is_(None))).limit(1)):
        raise DomainError("The storage clock has started; this carpet cannot leave READY")
    if to_status in ("QUEUED", "CLEANING"):
        approval = settings.get(session, "carpet.require_quotation_approval")
        quote = session.scalar(
            select(Quotation).join(QuotationLine, QuotationLine.quotation_id == Quotation.id)
            .where(QuotationLine.carpet_item_id == item.id, Quotation.status != "DRAFT")
            .order_by(Quotation.revision_no.desc()).limit(1))
        if quote is None or (approval and quote.approved_at is None):
            raise DomainError("An issued" + (" and approved" if approval else "")
                              + " quotation is required")
    if to_status == "READY" and not correcting:
        passed = session.scalar(select(QualityCheck.result)
                                .where(QualityCheck.carpet_item_id == item.id)
                                .order_by(QualityCheck.id.desc()).limit(1))
        if passed != "PASS":
            raise DomainError("A passed quality inspection is required")
    item = workflow.change_item_status(session, item.id, to_status, actor_id, reason,
                                       waive_evidence)
    if to_status == "READY":
        order = session.get(CarpetOrder, item.carpet_order_id)
        notifications.enqueue(session, f"carpet.ready:{item.id}", "CARPET_READY",
                              {"item_ref": item.item_ref, "order_ref": order.order_ref,
                               "carpet_item_id": item.id}, customer_id=order.customer_id)
    refresh_order_status(session, item.carpet_order_id)
    return item


@atomic
def inspect(session: Session, item_id: int, result: str, actor_id: int,
            notes: str | None) -> QualityCheck:
    item = lock(session, CarpetItem, item_id)
    if item.item_status != "INSPECTION" or result not in ("PASS", "FAIL"):
        raise DomainError("Item must be in INSPECTION and result PASS or FAIL")
    check = QualityCheck(carpet_item_id=item_id, result=result, notes=notes, inspected_by=actor_id)
    session.add(check)
    session.flush()
    transition(session, item_id, "READY" if result == "PASS" else "RECLEAN", actor_id, notes)
    return check


@dataclass(frozen=True)
class Discount:
    amount: Decimal
    reason: str


@atomic
def create_quotation(session: Session, order_id: int, actor_id: int,
                     discounts: dict[tuple[int, int], Discount] | None = None) -> Quotation:
    """Creates and issues a new revision from current measurements and prices."""
    discounts = discounts or {}
    if discounts and not has_permission(session, actor_id, "invoice.issue"):
        raise DomainError("User may not apply discounts")
    order = lock(session, CarpetOrder, order_id)
    inclusive = settings.get(session, "billing.tax_inclusive")
    revision = session.scalar(select(func.coalesce(func.max(Quotation.revision_no), 0))
                              .where(Quotation.carpet_order_id == order_id)) + 1
    quote = Quotation(quotation_ref=next_number(session, "QUOTATION"), carpet_order_id=order_id,
                      revision_no=revision, currency_code=business_profile(session).currency_code,
                      tax_inclusive=inclusive, subtotal=ZERO, discount_total=ZERO,
                      tax_total=ZERO, total=ZERO, status="DRAFT", created_by=actor_id)
    session.add(quote)
    session.flush()
    lines = []
    items = session.scalars(select(CarpetItem).where(
        CarpetItem.carpet_order_id == order_id,
        CarpetItem.item_status.not_in(("CANCELLED", "RELEASED")))).all()
    for item in items:
        workflow.assert_ready_for_cleaning(session, item.id, require_evidence=False)
        measure = session.scalar(select(CarpetMeasurement)
                                 .where(CarpetMeasurement.carpet_item_id == item.id)
                                 .order_by(CarpetMeasurement.revision_no.desc()).limit(1))
        area = billable_area(measure.area_sqm, measure.rounding_rule_code)
        chosen = session.scalars(select(CarpetItemService).where(
            CarpetItemService.carpet_item_id == item.id,
            CarpetItemService.status == "ACTIVE")).all()
        if not chosen:
            raise DomainError(f"Carpet {item.item_ref} has no services")
        for selection in chosen:
            service = session.get(Service, selection.service_id)
            price = price_for(session, service.id)
            per_sqm = service.pricing_model == "PER_SQM"
            unit = price.rate_per_sqm if per_sqm else price.amount
            if unit is None:
                raise DomainError(f"Price for {service.name} does not match its pricing model")
            quantity = area.quantize(Decimal("0.001")) if per_sqm else Decimal(1)
            gross_quantity, gross_price = quantity, unit
            if per_sqm and area != quantity:
                raise DomainError("Billable area has more than three decimals; "
                                  "choose a rounding rule coarser than EXACT")
            discount = discounts.get((item.id, service.id))
            line = QuotationLine(
                quotation_id=quote.id, carpet_item_id=item.id, service_id=service.id,
                description_snapshot=f"{service.name} ({item.item_ref})"[:255],
                area_sqm_snapshot=area if per_sqm else None,
                rate_per_sqm_snapshot=unit if per_sqm else None,
                unit_code="SQM" if per_sqm else "EACH",
                discount_reason=require_text(discount.reason, "Discount reason")
                if discount else None,
                **line_amounts(gross_quantity, gross_price, tax_rate_for(session, price),
                               inclusive, discount.amount if discount else ZERO))
            session.add(line)
            lines.append(line)
    if not lines:
        raise DomainError("Nothing to quote")
    session.flush()
    for key, value in header_totals(lines).items():
        setattr(quote, key, value)
    quote.status, quote.issued_at = "ISSUED", utcnow()
    session.flush()
    approval = settings.get(session, "carpet.require_quotation_approval")
    notifications.enqueue(session, f"quotation:{quote.id}", "QUOTATION",
                          {"order_ref": order.order_ref, "quotation_ref": quote.quotation_ref,
                           "currency": quote.currency_code, "total": quote.total},
                          customer_id=order.customer_id)
    for item in items:
        if item.item_status in ("AWAITING_MEASUREMENT", "AWAITING_CONDITION"):
            workflow.change_item_status(session, item.id, "QUOTED", actor_id)
        if item.item_status == "QUOTED" and approval:
            workflow.change_item_status(session, item.id, "AWAITING_APPROVAL", actor_id)
    refresh_order_status(session, order_id)
    return quote


@atomic
def approve_quotation(session: Session, quotation_id: int, actor_id: int,
                      evidence: str) -> Quotation:
    quote = session.get(Quotation, quotation_id)
    if quote is None:
        raise DomainError("Quotation not found")
    lock(session, CarpetOrder, quote.carpet_order_id)
    quote = lock(session, Quotation, quotation_id)
    newest = session.scalar(select(func.max(Quotation.revision_no))
                            .where(Quotation.carpet_order_id == quote.carpet_order_id))
    if quote.status != "ISSUED" or quote.revision_no != newest:
        raise DomainError("Only the latest issued quotation can be approved")
    quote.status = "APPROVED"
    quote.approved_at = quote.approved_by_customer_at = utcnow()
    audit(session, actor_id, "quotation.approve", "quotation", quote.id,
          reason=require_text(evidence, "Approval evidence")[:500])
    session.flush()
    return quote


@atomic
def invoice_order(session: Session, order_id: int, actor_id: int) -> list[Invoice]:
    """Bill every not-yet-billed line of the latest quotation (one invoice, or one per carpet)."""
    order = lock(session, CarpetOrder, order_id)
    quote = session.scalar(select(Quotation)
                           .where(Quotation.carpet_order_id == order_id, Quotation.status != "DRAFT")
                           .order_by(Quotation.revision_no.desc()).limit(1))
    if quote is None:
        raise DomainError("No issued quotation")
    if settings.get(session, "carpet.require_quotation_approval") and quote.approved_at is None:
        raise DomainError("The quotation has not been approved")
    billed = set(session.execute(
        select(InvoiceLine.carpet_item_id, InvoiceLine.service_id)
        .join(InvoiceSource, InvoiceSource.invoice_id == InvoiceLine.invoice_id)
        .where(InvoiceSource.carpet_order_id == order_id,
               InvoiceLine.carpet_item_id.is_not(None))).all())
    pending = session.scalars(
        select(QuotationLine).join(CarpetItem, CarpetItem.id == QuotationLine.carpet_item_id)
        .where(QuotationLine.quotation_id == quote.id,
               CarpetItem.item_status != "CANCELLED")).all()
    pending = [l for l in pending if (l.carpet_item_id, l.service_id) not in billed]
    if not pending:
        raise DomainError("Everything quoted is already invoiced; use adjustment notes")
    per_item = settings.get(session, "billing.invoice_scope") == "ITEM"
    groups: dict[int, list] = {}
    for line in pending:
        groups.setdefault(line.carpet_item_id if per_item else 0, []).append(line)
    result = []
    copied = ("service_id", "carpet_item_id", "description_snapshot", "quantity", "unit_code",
              "unit_price", "tax_inclusive", "gross_amount", "discount_amount",
              "discount_reason", "tax_rate", "tax_amount", "line_total")
    for source_lines in groups.values():
        invoice = Invoice(invoice_ref=next_number(session, "INVOICE"),
                          customer_id=order.customer_id, currency_code=quote.currency_code,
                          tax_inclusive=quote.tax_inclusive, created_by=actor_id,
                          **header_totals(source_lines))
        session.add(invoice)
        session.flush()
        session.add(InvoiceSource(invoice_id=invoice.id, carpet_order_id=order_id))
        session.add_all([InvoiceLine(invoice_id=invoice.id, line_type="SERVICE",
                                     **{name: getattr(line, name) for name in copied})
                         for line in source_lines])
        session.flush()
        result.append(issue_invoice(session, invoice.id, actor_id))
    return result
