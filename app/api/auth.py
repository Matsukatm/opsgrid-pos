"""Sessions, users and roles."""
from datetime import timedelta

from fastapi import Depends, Header, Request, Response
from pydantic import BaseModel, Field
from sqlalchemy import delete, select, update
from sqlalchemy.orm import Session

from app.api.common import (client_ip, current_user, fetch, get_db, page, phone_e164, require,
                            router, row, rows)
from app.core import security
from app.core.app_config import config
from app.core.errors import ApiError, error_response
from app.core.ratelimit import limit
from app.db.session import utcnow
from app.models import Permission, RefreshSession, Role, RolePermission, User, UserRole
from app.services.common import DomainError, audit

auth = router("/auth", "auth")
users = router("/users", "users")
COOKIE = "pos_refresh"
_DUMMY_HASH: list[str] = []


class Login(BaseModel):
    username: str = Field(max_length=80)
    password: str = Field(max_length=200)
    device_label: str | None = Field(None, max_length=100)


class PasswordChange(BaseModel):
    current_password: str = Field(max_length=200)
    new_password: str = Field(min_length=10, max_length=200)


def _issue(db: Session, response: Response, user: User, request: Request,
           device: str | None) -> dict:
    cfg = config()
    raw = security.new_token()
    session_row = RefreshSession(user_id=user.id, token_hash=security.token_digest(raw),
                                 expires_at=utcnow() + timedelta(days=cfg.refresh_days),
                                 device_label=device, ip_address=client_ip(request))
    db.add(session_row)
    db.flush()
    response.set_cookie(COOKIE, raw, max_age=cfg.refresh_days * 86400, httponly=True,
                        secure=cfg.cookie_secure, samesite="strict", path="/api/v1/auth")
    token = security.sign({"sub": str(user.id), "sid": str(session_row.id)}, "access",
                          cfg.access_minutes)
    return {"access_token": token, "token_type": "bearer",
            "must_change_password": user.must_change_password}


def revoke_all(db: Session, user_id: int) -> None:
    db.execute(update(RefreshSession).where(
        RefreshSession.user_id == user_id, RefreshSession.revoked_at.is_(None))
        .values(revoked_at=utcnow()))


@auth.post("/login")
def login(body: Login, request: Request, response: Response, db: Session = Depends(get_db)):
    limit("login-ip", client_ip(request), 30, 900)
    limit("login-user", body.username.lower(), 8, 900)
    user = db.scalar(select(User).where(User.username == body.username))
    if not _DUMMY_HASH:
        _DUMMY_HASH.append(security.hash_password(security.new_token()))
    ok = security.verify_password(user.password_hash if user else _DUMMY_HASH[0], body.password)
    if not (user and ok and user.is_active):
        if user:
            audit(db, user.id, "auth.login_failed", "user", user.id)
        return error_response(401, "invalid_credentials", "Wrong username or password")
    user.last_login_at = utcnow()
    audit(db, user.id, "auth.login", "user", user.id)
    return _issue(db, response, user, request, body.device_label)


@auth.post("/refresh")
def refresh(request: Request, response: Response, db: Session = Depends(get_db),
            x_requested_with: str = Header(...)):
    limit("refresh", client_ip(request), 120, 900)
    raw = request.cookies.get(COOKIE)
    found = db.scalar(select(RefreshSession).where(
        RefreshSession.token_hash == security.token_digest(raw or "")).with_for_update())
    if not raw or not found:
        return error_response(401, "unauthenticated", "Sign in required")
    if found.revoked_at:  # reuse of a rotated token: assume theft
        revoke_all(db, found.user_id)
        audit(db, found.user_id, "auth.refresh_reuse", "user", found.user_id)
        return error_response(401, "unauthenticated", "Session ended")
    user = db.get(User, found.user_id)
    if found.expires_at <= utcnow() or not user.is_active:
        return error_response(401, "unauthenticated", "Session ended")
    found.revoked_at = utcnow()
    return _issue(db, response, user, request, found.device_label)


@auth.post("/logout", status_code=204)
def logout(request: Request, response: Response, user: User = Depends(current_user),
           db: Session = Depends(get_db)):
    db.get(RefreshSession, request.state.session_id).revoked_at = utcnow()
    response.delete_cookie(COOKIE, path="/api/v1/auth")


@auth.get("/me")
def me(user: User = Depends(current_user), db: Session = Depends(get_db)):
    codes = db.scalars(
        select(Permission.permission_code).distinct()
        .join(RolePermission, RolePermission.permission_id == Permission.id)
        .join(UserRole, UserRole.role_id == RolePermission.role_id)
        .where(UserRole.user_id == user.id)).all()
    return {**row(user), "permissions": sorted(codes)}


@auth.post("/change-password", status_code=204)
def change_password(body: PasswordChange, user: User = Depends(current_user),
                    db: Session = Depends(get_db)):
    limit("password", str(user.id), 8, 900)
    if not security.verify_password(user.password_hash, body.current_password):
        raise DomainError("Current password is wrong")
    if body.new_password == body.current_password:
        raise DomainError("Choose a different password")
    user.password_hash = security.hash_password(body.new_password)
    user.must_change_password = False
    revoke_all(db, user.id)
    audit(db, user.id, "auth.password_changed", "user", user.id)


class NewUser(BaseModel):
    full_name: str = Field(min_length=1, max_length=150)
    username: str = Field(min_length=3, max_length=80)
    email: str | None = Field(None, max_length=254)
    phone: str | None = None
    temporary_password: str = Field(min_length=10, max_length=200)
    role_ids: list[int] = []


class UserPatch(BaseModel):
    full_name: str | None = Field(None, min_length=1, max_length=150)
    email: str | None = Field(None, max_length=254)
    phone: str | None = None
    is_active: bool | None = None
    temporary_password: str | None = Field(None, min_length=10, max_length=200)
    role_ids: list[int] | None = None


class NewRole(BaseModel):
    role_code: str = Field(pattern=r"^[A-Z0-9_]{2,50}$")
    role_name: str = Field(min_length=1, max_length=100)
    description: str | None = Field(None, max_length=255)


class RolePermissions(BaseModel):
    permission_codes: list[str]


def _owner_role_id(db: Session) -> int:
    return db.scalar(select(Role.id).where(Role.role_code == "OWNER"))


def _is_owner(db: Session, user_id: int) -> bool:
    return db.get(UserRole, (user_id, _owner_role_id(db))) is not None


def _set_roles(db: Session, user: User, role_ids: list[int], actor: User) -> None:
    owner = _owner_role_id(db)
    if (owner in role_ids) != _is_owner(db, user.id) and not _is_owner(db, actor.id):
        raise ApiError(403, "forbidden", "Only an owner can grant or remove the owner role")
    before = db.scalars(select(UserRole.role_id).where(UserRole.user_id == user.id)).all()
    db.execute(delete(UserRole).where(UserRole.user_id == user.id))
    for role_id in set(role_ids):
        fetch(db, Role, role_id)
        db.add(UserRole(user_id=user.id, role_id=role_id, assigned_by=actor.id))
    db.flush()
    if db.scalar(select(UserRole.user_id).join(User, User.id == UserRole.user_id)
                 .where(UserRole.role_id == owner, User.is_active.is_(True)).limit(1)) is None:
        raise DomainError("At least one active owner is required")
    audit(db, actor.id, "user.roles", "user", user.id,
          before={"roles": list(before)}, after={"roles": sorted(set(role_ids))})


@users.get("")
def list_users(page_no: int = 1, db: Session = Depends(get_db),
               _: User = Depends(require("user.manage"))):
    return page(db, select(User).order_by(User.full_name), page_no)


@users.post("", status_code=201)
def create_user(body: NewUser, db: Session = Depends(get_db),
                actor: User = Depends(require("user.manage"))):
    user = User(full_name=body.full_name, username=body.username, email=body.email,
                phone=phone_e164(body.phone) if body.phone else None,
                password_hash=security.hash_password(body.temporary_password))
    db.add(user)
    db.flush()
    _set_roles(db, user, body.role_ids, actor)
    audit(db, actor.id, "user.create", "user", user.id, after={"username": user.username})
    return row(user)


@users.patch("/{user_id}")
def update_user(user_id: int, body: UserPatch, db: Session = Depends(get_db),
                actor: User = Depends(require("user.manage"))):
    user = fetch(db, User, user_id)
    if _is_owner(db, user.id) and not _is_owner(db, actor.id):
        raise ApiError(403, "forbidden", "Only an owner can change an owner account")
    changes = body.model_dump(exclude_unset=True)
    for name in ("full_name", "email", "is_active"):
        if name in changes and not (name != "email" and changes[name] is None):
            setattr(user, name, changes[name])
    if "phone" in changes:
        user.phone = phone_e164(body.phone) if body.phone else None
    if body.temporary_password:
        user.password_hash = security.hash_password(body.temporary_password)
        user.must_change_password = True
    if body.temporary_password or body.is_active is False:
        revoke_all(db, user.id)
    db.flush()
    _set_roles(db, user, body.role_ids if body.role_ids is not None else list(db.scalars(
        select(UserRole.role_id).where(UserRole.user_id == user.id))), actor)
    audit(db, actor.id, "user.update", "user", user.id,
          after={"fields": sorted(k for k in changes if k != "temporary_password"),
                 "password_reset": bool(body.temporary_password)})
    return row(user)


@users.get("/roles")
def list_roles(db: Session = Depends(get_db), _: User = Depends(require("user.manage"))):
    grants = db.execute(select(RolePermission.role_id, Permission.permission_code)
                        .join(Permission, Permission.id == RolePermission.permission_id)).all()
    return {"roles": [{**row(r), "permissions": sorted(c for i, c in grants if i == r.id)}
                      for r in db.scalars(select(Role))],
            "permissions": rows(db.scalars(select(Permission)))}


@users.post("/roles", status_code=201)
def create_role(body: NewRole, db: Session = Depends(get_db),
                actor: User = Depends(require("user.manage"))):
    role = Role(**body.model_dump())
    db.add(role)
    db.flush()
    audit(db, actor.id, "role.create", "role", role.id, after={"code": role.role_code})
    return row(role)


@users.put("/roles/{role_id}/permissions", status_code=204)
def set_role_permissions(role_id: int, body: RolePermissions, db: Session = Depends(get_db),
                         actor: User = Depends(require("user.manage"))):
    role = fetch(db, Role, role_id)
    if not _is_owner(db, actor.id) or role.role_code == "OWNER":
        raise ApiError(403, "forbidden", "Only an owner can edit non-owner role permissions")
    found = db.scalars(select(Permission)
                       .where(Permission.permission_code.in_(body.permission_codes))).all()
    if len(found) != len(set(body.permission_codes)):
        raise DomainError("Unknown permission code")
    db.execute(delete(RolePermission).where(RolePermission.role_id == role_id))
    db.add_all([RolePermission(role_id=role_id, permission_id=p.id) for p in found])
    audit(db, actor.id, "role.permissions", "role", role_id,
          after={"permissions": sorted(body.permission_codes)})
