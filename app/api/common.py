"""Transaction per request, authentication, permissions, entitlement and serialisation."""
import re
from datetime import date, datetime, time, timezone
from decimal import Decimal
from typing import Any

from fastapi import APIRouter, Depends, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.routing import APIRoute
from sqlalchemy import func, inspect, select
from sqlalchemy.orm import Session

from app.core import security
from app.core.app_config import config
from app.core.errors import ApiError
from app.db.session import session_factory, utcnow
from app.models import ModuleEntitlement, RefreshSession, User
from app.services.common import DomainError, has_permission

HIDDEN = {"password_hash", "token_hash", "primary_key_guard", "current_vehicle_id",
          "active_item_id", "active_flag", "scope_key"}


class TransactionRoute(APIRoute):
    """Commit after the handler succeeds and before the response is sent."""

    def get_route_handler(self):
        handler = super().get_route_handler()

        async def run(request: Request):
            session = session_factory()()
            request.state.db = session
            try:
                response = await handler(request)
                await run_in_threadpool(session.commit)
                return response
            except Exception:
                await run_in_threadpool(session.rollback)
                raise
            finally:
                await run_in_threadpool(session.close)

        return run


def router(prefix: str, tag: str, *dependencies) -> APIRouter:
    return APIRouter(prefix=prefix, tags=[tag], route_class=TransactionRoute,
                     dependencies=list(dependencies))


def get_db(request: Request) -> Session:
    return request.state.db


def client_ip(request: Request) -> str:
    if config().trust_proxy and request.headers.get("x-forwarded-for"):
        return request.headers["x-forwarded-for"].split(",")[-1].strip()[:45]
    return request.client.host if request.client else "unknown"


def current_user(request: Request, db: Session = Depends(get_db)) -> User:
    header = request.headers.get("authorization", "")
    claims = security.unsign(header[7:], "access") if header.startswith("Bearer ") else None
    if not claims:
        raise ApiError(401, "unauthenticated", "Sign in required")
    user = db.get(User, int(claims["sub"]))
    session_row = db.get(RefreshSession, int(claims["sid"]))
    if (not user or not user.is_active or not session_row or session_row.revoked_at
            or session_row.expires_at <= utcnow()):
        raise ApiError(401, "unauthenticated", "Session ended")
    request.state.session_id = session_row.id
    if user.must_change_password and not request.url.path.endswith(
            ("/auth/me", "/auth/change-password", "/auth/logout")):
        raise ApiError(403, "password_change_required", "Change your password first")
    return user


def require(*codes: str):
    """User needs any one of the codes."""
    def check(user: User = Depends(current_user), db: Session = Depends(get_db)) -> User:
        if not any(has_permission(db, user.id, code) for code in codes):
            raise ApiError(403, "forbidden", "You do not have permission")
        return user
    return check


def module_active(db: Session, code: str) -> bool:
    row = db.scalar(select(ModuleEntitlement).where(
        ModuleEntitlement.module_code == code, ModuleEntitlement.feature_code == ""))
    return bool(row and row.is_enabled and (row.expires_at is None or row.expires_at > utcnow()))


def module(code: str):
    """Disabled modules stay readable (history) but accept no writes."""
    def check(request: Request, db: Session = Depends(get_db)) -> None:
        if request.method not in ("GET", "HEAD") and not module_active(db, code):
            raise ApiError(403, "module_disabled", f"The {code} module is not enabled")
    return Depends(check)


def value(item: Any) -> Any:
    if isinstance(item, Decimal):
        return str(item)
    if isinstance(item, datetime):
        return item.isoformat() + "Z"
    if isinstance(item, (date, time)):
        return item.isoformat()
    return item


def row(obj: Any) -> dict:
    return {a.key: value(getattr(obj, a.key)) for a in inspect(type(obj)).column_attrs
            if a.key not in HIDDEN}


def rows(items) -> list[dict]:
    return [row(i) for i in items]


def page(db: Session, query, page_no: int = 1, size: int = 25) -> dict:
    page_no, size = max(page_no, 1), min(max(size, 1), 100)
    total = db.scalar(select(func.count()).select_from(query.order_by(None).subquery()))
    found = db.scalars(query.offset((page_no - 1) * size).limit(size)).all()
    return {"items": rows(found), "page": page_no, "page_size": size, "total": total}


def fetch(db: Session, model, identity) -> Any:
    found = db.get(model, identity)
    if found is None:
        raise ApiError(404, "not_found", f"{model.__name__} not found")
    return found


def naive_utc(moment: datetime | None) -> datetime | None:
    if moment is None:
        return None
    if moment.tzinfo is None:
        raise DomainError("Timestamps must include a timezone offset")
    return moment.astimezone(timezone.utc).replace(tzinfo=None)


def phone_e164(raw: str) -> str:
    cleaned = re.sub(r"[\s\-()]", "", raw or "")
    code = config().default_country_code
    if cleaned.startswith("0"):
        cleaned = f"+{code}{cleaned[1:]}"
    elif cleaned.startswith(code):
        cleaned = f"+{cleaned}"
    if not re.fullmatch(r"\+[1-9]\d{7,14}", cleaned):
        raise DomainError("Invalid phone number")
    return cleaned
