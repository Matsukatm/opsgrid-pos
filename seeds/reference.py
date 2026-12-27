"""Repeatable reference seed. Only inserts missing rows; never overwrites.

Run manually:  python -m seeds.reference
"""
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.session import session_scope
from app.models import (BusinessSetting, DocumentSequence, ModuleEntitlement, Permission, Role,
                        RolePermission)

ROLES = ("Owner", "Manager", "Receptionist", "Cashier", "Cleaner", "Driver")
PERMISSIONS = {
    "user.manage": "Manage users and roles",
    "settings.manage": "Change business configuration",
    "customer.manage": "Create and edit customers",
    "catalogue.manage": "Manage services and prices",
    "pickup.manage": "Confirm and dispatch pickups",
    "carpet.measure": "Record measurements",
    "carpet.process": "Update carpet workflow",
    "order.release": "Release carpets",
    "order.release_override": "Release despite blockers",
    "booking.manage": "Manage bookings and jobs",
    "invoice.issue": "Issue invoices",
    "adjustment.issue": "Issue credit and debit notes",
    "payment.record": "Record and allocate payments",
    "payment.reverse": "Reverse allocations",
    "refund.approve": "Approve refunds",
    "report.view": "View reports",
}
MODULES = ("CARPET", "CAR_WASH", "PICKUP_DELIVERY")
SETTINGS = {  # key: value_type. Values stay null until the business decides.
    "storage.clock_event": "string",
    "storage.count_event_day": "boolean",
    "storage.charge_release_day": "boolean",
    "storage.order_clock_anchor": "string",
    "booking.slot_minutes": "integer",
    "billing.allow_combined_invoices": "boolean",
    "billing.tax_inclusive": "boolean",
    "carpet.rounding_rule_code": "string",
    "carpet.require_quotation_approval": "boolean",
    "retention.customer_records_days": "integer",
    "retention.condition_photos_days": "integer",
    "numbering.reset_policy": "string",
}
SEQUENCES = {
    "CUSTOMER": "CUS", "PICKUP": "PKR", "DISPATCH": "DSP", "ORDER": "ORD", "ITEM": "CPT",
    "DELIVERY": "DLV", "BOOKING": "BKG", "JOB": "JOB", "QUOTATION": "QTN", "INVOICE": "INV",
    "ADJUSTMENT": "ADJ", "PAYMENT": "PAY", "REFUND": "RFD",
}


def _ensure(session: Session, model, defaults: dict | None = None, **keys):
    row = session.scalar(select(model).filter_by(**keys))
    if row is None:
        row = model(**keys, **(defaults or {}))
        session.add(row)
        session.flush()
    return row


def seed(session: Session) -> None:
    roles = {name: _ensure(session, Role, {"role_name": name, "is_system_role": True},
                           role_code=name.upper()) for name in ROLES}
    for code, description in PERMISSIONS.items():
        permission = _ensure(session, Permission, {"description": description},
                             permission_code=code)
        # Only OWNER is mapped; other role mappings are a client decision.
        _ensure(session, RolePermission, role_id=roles["Owner"].id, permission_id=permission.id)
    for module in MODULES:
        _ensure(session, ModuleEntitlement, {"is_enabled": False},
                module_code=module, feature_code="")
    for key, value_type in SETTINGS.items():
        _ensure(session, BusinessSetting, {"setting_value": None, "value_type": value_type},
                setting_key=key)
    for document_type, prefix in SEQUENCES.items():
        _ensure(session, DocumentSequence, {"prefix": prefix, "current_value": 0},
                document_type=document_type, period_key="NEVER")


if __name__ == "__main__":
    with session_scope() as db_session:
        seed(db_session)
