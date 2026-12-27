"""Catalogue of business settings. A null value means the decision is still open."""
from decimal import Decimal, InvalidOperation
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import BusinessSetting
from app.services.common import ConfigurationError, DomainError

# key: (value_type, allowed values or None, safe default or None)
DEFINITIONS: dict[str, tuple[str, tuple | None, Any]] = {
    "storage.clock_event": ("string", ("READY", "NOTIFIED"), None),
    "storage.count_event_day": ("boolean", None, None),
    "storage.charge_release_day": ("boolean", None, None),
    "storage.order_clock_anchor": ("string", ("FIRST_ITEM", "LAST_ITEM"), None),
    "booking.slot_minutes": ("integer", None, None),
    "booking.hold_on_request": ("boolean", None, True),
    "billing.allow_combined_invoices": ("boolean", None, False),
    "billing.tax_inclusive": ("boolean", None, None),
    "billing.default_tax_rate": ("decimal", None, None),
    "billing.storage_tax_rate": ("decimal", None, None),
    "billing.invoice_scope": ("string", ("ORDER", "ITEM"), "ORDER"),
    "carpet.rounding_rule_code": ("string", ("EXACT", "HALF_UP_2DP", "UP_2DP", "UP_0_1",
                                             "UP_0_5", "UP_1"), None),
    "carpet.require_quotation_approval": ("boolean", None, None),
    "carpet.status_transitions": ("json", None, None),
    "release.payment_rule": ("string", ("ORDER_SETTLED", "ITEM_COVERAGE"), "ORDER_SETTLED"),
    "release.shared_charge_rule": ("string", ("SETTLE_BEFORE_ANY", "SETTLE_WITH_LAST"),
                                   "SETTLE_BEFORE_ANY"),
    "delivery.require_otp": ("boolean", None, False),
    "carwash.require_payment_before_handover": ("boolean", None, True),
    "payments.enabled_methods": ("json", None, ["CASH"]),
    "notification.ready_clock_trigger": ("string", ("ACCEPTED", "DELIVERED"), None),
    "notification.max_attempts": ("integer", None, 5),
    "notification.storage_reminder_days_before": ("json", None, [2, 0]),
    "retention.customer_records_days": ("integer", None, None),
    "retention.condition_photos_days": ("integer", None, None),
    "numbering.reset_policy": ("string", ("NEVER",), "NEVER"),
}


def get(session: Session, key: str) -> Any:
    """Configured value, else the documented default, else ConfigurationError."""
    value_type, allowed, default = DEFINITIONS[key]
    value = session.scalar(select(BusinessSetting.setting_value)
                           .where(BusinessSetting.setting_key == key))
    if value is None:
        if default is None:
            raise ConfigurationError(f"Setting '{key}' has not been configured")
        return default
    return validate(key, value)


def validate(key: str, value: Any) -> Any:
    if key not in DEFINITIONS:
        raise DomainError(f"Unknown setting '{key}'")
    value_type, allowed, _ = DEFINITIONS[key]
    valid = {"string": lambda: isinstance(value, str),
             "boolean": lambda: type(value) is bool,
             "integer": lambda: type(value) is int and value > 0,
             "decimal": lambda: isinstance(value, str),
             "json": lambda: isinstance(value, (list, dict))}[value_type]()
    if valid and value_type == "decimal":
        try:
            valid = Decimal(0) <= Decimal(value) < Decimal(1)
        except InvalidOperation:
            valid = False
    if valid and allowed:
        valid = value in allowed
    if valid and key == "payments.enabled_methods":
        valid = isinstance(value, list) and set(value) <= {"CASH", "MPESA", "BANK", "CARD"}
    if valid and key == "notification.storage_reminder_days_before":
        valid = isinstance(value, list) and all(type(v) is int and v >= 0 for v in value)
    if valid and key == "carpet.status_transitions":
        valid = isinstance(value, dict) and all(
            isinstance(v, list) and all(isinstance(s, str) and len(s) <= 30 for s in v)
            for v in value.values())
    if not valid:
        raise DomainError(f"Invalid value for '{key}'")
    return value
