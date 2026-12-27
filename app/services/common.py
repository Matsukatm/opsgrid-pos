"""Shared helpers. Services never commit; the caller owns the transaction."""
from decimal import ROUND_HALF_UP, Decimal
from functools import wraps
from typing import Any, TypeVar
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import (AuditEvent, BusinessProfile, BusinessSetting, ModuleEntitlement,
                        Permission, RolePermission, UserRole)

ModelT = TypeVar("ModelT")
CENT = Decimal("0.01")
ZERO = Decimal("0.00")


class DomainError(Exception):
    """A business rule was violated."""


class ConfigurationError(DomainError):
    """A required business decision has not been configured."""


def atomic(function):
    """Run a service in a savepoint so a failure leaves no partial writes."""
    @wraps(function)
    def wrapper(session: Session, *args, **kwargs):
        with session.begin_nested():
            return function(session, *args, **kwargs)
    return wrapper


def lock(session: Session, model: type[ModelT], identity: int) -> ModelT:
    row = session.get(model, identity, with_for_update=True, populate_existing=True)
    if row is None:
        raise DomainError(f"{model.__name__} {identity} not found")
    return row


def money(value: Decimal) -> Decimal:
    if not isinstance(value, Decimal) or not value.is_finite():
        raise DomainError("Monetary values must be finite Decimal instances")
    return value.quantize(CENT, rounding=ROUND_HALF_UP)


def positive_money(value: Decimal) -> Decimal:
    if money(value) != value or value <= 0:
        raise DomainError("Amount must be positive with at most two decimal places")
    return money(value)


def require_text(value: str, label: str) -> str:
    cleaned = (value or "").strip()
    if not cleaned:
        raise DomainError(f"{label} is required")
    return cleaned


def require_setting(session: Session, key: str, expected: type, allowed: tuple = ()) -> Any:
    row = session.scalar(select(BusinessSetting).where(BusinessSetting.setting_key == key))
    value = None if row is None else row.setting_value
    if value is None:
        raise ConfigurationError(f"Setting '{key}' has not been configured")
    if type(value) is not expected or (allowed and value not in allowed):
        raise ConfigurationError(f"Setting '{key}' has an invalid value")
    return value


def business_profile(session: Session) -> BusinessProfile:
    profile = session.scalar(select(BusinessProfile))
    if profile is None:
        raise ConfigurationError("business_profile has not been created")
    return profile


def business_zone(session: Session) -> ZoneInfo:
    return ZoneInfo(business_profile(session).timezone)


def module_enabled(session: Session, module_code: str, feature_code: str = "") -> bool:
    row = session.scalar(select(ModuleEntitlement).where(
        ModuleEntitlement.module_code == module_code,
        ModuleEntitlement.feature_code == feature_code))
    return row is not None and row.is_enabled


def has_permission(session: Session, user_id: int, code: str) -> bool:
    query = (select(Permission.id)
             .join(RolePermission, RolePermission.permission_id == Permission.id)
             .join(UserRole, UserRole.role_id == RolePermission.role_id)
             .where(UserRole.user_id == user_id, Permission.permission_code == code))
    return session.scalar(query.limit(1)) is not None


def audit(session: Session, actor_id: int | None, action: str, entity_type: str, entity_id: int,
          *, before: dict | None = None, after: dict | None = None, reason: str | None = None) -> None:
    """before/after must be JSON-serialisable and must not contain secrets."""
    session.add(AuditEvent(actor_user_id=actor_id, action_code=action, entity_type=entity_type,
                           entity_id=entity_id, before_json=before, after_json=after, reason=reason))
