"""Business profile, settings, catalogue, storage policy, hours and bays."""
from datetime import date, datetime, time
from decimal import Decimal
from zoneinfo import ZoneInfo

from fastapi import Depends
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.common import (current_user, fetch, get_db, module_active, naive_utc, require,
                            router, row, rows)
from app.db.session import utcnow
from app.models import (BusinessHour, BusinessHourException, BusinessSetting, Service,
                        ServiceCategory, ServicePrice, StoragePolicy, User, WashBay)
from app.services import settings
from app.services.common import DomainError, audit, business_profile

config_router = router("/configuration", "configuration")
catalogue = router("/services", "catalogue")
MODULES = ("CARPET", "CAR_WASH", "PICKUP_DELIVERY")
admin = require("settings.manage")


class Profile(BaseModel):
    business_name: str = Field(min_length=1, max_length=150)
    legal_name: str | None = Field(None, max_length=200)
    phone: str = Field(max_length=20)
    email: str | None = Field(None, max_length=254)
    address_text: str | None = None
    timezone: str = "Africa/Nairobi"
    tax_registration_no: str | None = Field(None, max_length=50)
    receipt_footer: str | None = None


class SettingValue(BaseModel):
    value: str | int | bool | list | dict | None


class Category(BaseModel):
    category_code: str = Field(max_length=50)
    name: str = Field(max_length=120)
    module_code: str = Field(pattern="^(CARPET|CAR_WASH)$")


class ServiceIn(BaseModel):
    service_code: str = Field(max_length=50)
    module_code: str = Field(pattern="^(CARPET|CAR_WASH)$")
    name: str = Field(max_length=150)
    description: str | None = None
    pricing_model: str = Field(pattern="^(PER_SQM|FIXED)$")
    default_duration_minutes: int | None = Field(None, gt=0)
    service_category_id: int | None = None
    is_active: bool = True


class PriceIn(BaseModel):
    amount: Decimal | None = Field(None, ge=0, max_digits=12, decimal_places=2)
    rate_per_sqm: Decimal | None = Field(None, ge=0, max_digits=12, decimal_places=2)
    tax_rate: Decimal | None = Field(None, ge=0, lt=1, max_digits=7, decimal_places=4)
    effective_from: datetime | None = None
    is_public: bool = False


class PolicyIn(BaseModel):
    policy_name: str = Field(max_length=100)
    grace_calendar_days: int = Field(ge=0)
    daily_fee: Decimal = Field(ge=0, max_digits=12, decimal_places=2)
    charge_scope: str = Field(pattern="^(ITEM|ORDER)$")
    timezone_name: str = "Africa/Nairobi"
    effective_from: date
    effective_to: date | None = None
    is_active: bool = True


class HourIn(BaseModel):
    day_of_week: int = Field(ge=1, le=7)
    opens_at: time
    closes_at: time
    effective_from: date
    effective_to: date | None = None


class ExceptionIn(BaseModel):
    exception_date: date
    is_closed: bool = False
    opens_at: time | None = None
    closes_at: time | None = None
    reason: str | None = Field(None, max_length=255)


class BayIn(BaseModel):
    bay_code: str = Field(max_length=30)
    name: str = Field(max_length=100)
    is_active: bool = True


def _zone(name: str) -> None:
    try:
        ZoneInfo(name)
    except Exception as exc:
        raise DomainError("Unknown timezone") from exc


def _create(db: Session, actor: User, obj, kind: str) -> dict:
    db.add(obj)
    db.flush()
    result = row(obj)
    audit(db, actor.id, f"{kind}.create", kind, obj.id, after=result)
    return result


def _change(db: Session, actor: User, obj, data: dict, kind: str) -> dict:
    before = row(obj)
    for key, new in data.items():
        setattr(obj, key, new)
    db.flush()
    db.refresh(obj)
    audit(db, actor.id, f"{kind}.update", kind, obj.id, before=before, after=row(obj))
    return row(obj)


@config_router.get("/capabilities")
def capabilities(_: User = Depends(current_user), db: Session = Depends(get_db)):
    profile = business_profile(db)
    methods = settings.get(db, "payments.enabled_methods")
    return {"modules": {code: module_active(db, code) for code in MODULES},
            "business_name": profile.business_name, "currency": profile.currency_code,
            "timezone": profile.timezone, "payment_methods": methods}


@config_router.get("/profile")
def get_profile(_: User = Depends(current_user), db: Session = Depends(get_db)):
    return row(business_profile(db))


@config_router.put("/profile")
def put_profile(body: Profile, db: Session = Depends(get_db), actor: User = Depends(admin)):
    _zone(body.timezone)
    return _change(db, actor, business_profile(db), body.model_dump(), "business_profile")


@config_router.get("/settings")
def list_settings(db: Session = Depends(get_db), _: User = Depends(admin)):
    stored = {s.setting_key: s.setting_value for s in db.scalars(select(BusinessSetting))}
    return [{"key": key, "value": stored.get(key), "type": kind, "allowed": allowed,
             "default": default, "decision_required": stored.get(key) is None and default is None}
            for key, (kind, allowed, default) in settings.DEFINITIONS.items()]


@config_router.put("/settings/{key}")
def put_setting(key: str, body: SettingValue, db: Session = Depends(get_db),
                actor: User = Depends(admin)):
    if key not in settings.DEFINITIONS:
        raise DomainError("Unknown setting")
    if body.value is not None:
        settings.validate(key, body.value)
    found = db.scalar(select(BusinessSetting).where(BusinessSetting.setting_key == key))
    if found is None:
        found = BusinessSetting(setting_key=key, setting_value=None,
                                value_type=settings.DEFINITIONS[key][0])
        db.add(found)
        db.flush()
    before, found.setting_value, found.updated_by = found.setting_value, body.value, actor.id
    audit(db, actor.id, "setting.update", "business_setting", found.id,
          before={"value": before}, after={"value": body.value})
    return {"key": key, "value": body.value}


@config_router.get("/storage-policies")
def list_policies(db: Session = Depends(get_db), _: User = Depends(admin)):
    return rows(db.scalars(select(StoragePolicy)))


@config_router.post("/storage-policies", status_code=201)
def add_policy(body: PolicyIn, db: Session = Depends(get_db), actor: User = Depends(admin)):
    _zone(body.timezone_name)
    return _create(db, actor, StoragePolicy(**body.model_dump()), "storage_policy")


@config_router.post("/storage-policies/{policy_id}/retire")
def retire_policy(policy_id: int, effective_to: date, db: Session = Depends(get_db),
                  actor: User = Depends(admin)):
    """Existing snapshots keep their own values."""
    return _change(db, actor, fetch(db, StoragePolicy, policy_id),
                   {"effective_to": effective_to}, "storage_policy")


@config_router.get("/business-hours")
def hours(_: User = Depends(current_user), db: Session = Depends(get_db)):
    return {"weekly": rows(db.scalars(select(BusinessHour))),
            "exceptions": rows(db.scalars(select(BusinessHourException))),
            "bays": rows(db.scalars(select(WashBay)))}


@config_router.post("/business-hours", status_code=201)
def add_hours(body: HourIn, db: Session = Depends(get_db), actor: User = Depends(admin)):
    return _create(db, actor, BusinessHour(**body.model_dump()), "business_hour")


@config_router.post("/business-hours/{hour_id}/end")
def end_hours(hour_id: int, effective_to: date, db: Session = Depends(get_db),
              actor: User = Depends(admin)):
    return _change(db, actor, fetch(db, BusinessHour, hour_id),
                   {"effective_to": effective_to}, "business_hour")


@config_router.post("/hour-exceptions", status_code=201)
def add_exception(body: ExceptionIn, db: Session = Depends(get_db), actor: User = Depends(admin)):
    return _create(db, actor, BusinessHourException(**body.model_dump()), "hour_exception")


@config_router.post("/bays", status_code=201)
def add_bay(body: BayIn, db: Session = Depends(get_db), actor: User = Depends(admin)):
    return _create(db, actor, WashBay(**body.model_dump()), "wash_bay")


@config_router.put("/bays/{bay_id}")
def change_bay(bay_id: int, body: BayIn, db: Session = Depends(get_db),
               actor: User = Depends(admin)):
    return _change(db, actor, fetch(db, WashBay, bay_id), body.model_dump(), "wash_bay")


@catalogue.get("")
def list_services(module_code: str | None = None, _: User = Depends(current_user),
                  db: Session = Depends(get_db)):
    query = select(Service).order_by(Service.name)
    if module_code:
        query = query.where(Service.module_code == module_code)
    now = utcnow()
    prices = db.scalars(select(ServicePrice).where(
        ServicePrice.effective_from <= now,
        (ServicePrice.effective_to.is_(None)) | (ServicePrice.effective_to > now))
        .order_by(ServicePrice.effective_from)).all()
    current = {p.service_id: row(p) for p in prices}
    return [{**row(s), "current_price": current.get(s.id)} for s in db.scalars(query)]


@catalogue.post("/categories", status_code=201)
def add_category(body: Category, db: Session = Depends(get_db),
                 actor: User = Depends(require("catalogue.manage"))):
    return _create(db, actor, ServiceCategory(**body.model_dump()), "service_category")


@catalogue.post("", status_code=201)
def add_service(body: ServiceIn, db: Session = Depends(get_db),
                actor: User = Depends(require("catalogue.manage"))):
    return _create(db, actor, Service(**body.model_dump()), "service")


@catalogue.put("/{service_id}")
def change_service(service_id: int, body: ServiceIn, db: Session = Depends(get_db),
                   actor: User = Depends(require("catalogue.manage"))):
    found = fetch(db, Service, service_id)
    if found.module_code != body.module_code:
        raise DomainError("A service cannot move between modules")
    return _change(db, actor, found, body.model_dump(), "service")


@catalogue.post("/{service_id}/prices", status_code=201)
def add_price(service_id: int, body: PriceIn, db: Session = Depends(get_db),
              actor: User = Depends(require("catalogue.manage"))):
    """Closes the open price; past transactions keep their snapshots."""
    db.get(Service, service_id, with_for_update=True)
    fetch(db, Service, service_id)
    if body.amount is None and body.rate_per_sqm is None:
        raise DomainError("Provide amount or rate_per_sqm")
    start = naive_utc(body.effective_from) or utcnow()
    for old in db.scalars(select(ServicePrice).where(
            ServicePrice.service_id == service_id,
            (ServicePrice.effective_to.is_(None)) | (ServicePrice.effective_to > start))):
        if old.effective_from >= start:
            raise DomainError("A price already starts at or after this time")
        old.effective_to = start
    data = body.model_dump(exclude={"effective_from"})
    return _create(db, actor, ServicePrice(
        service_id=service_id, effective_from=start,
        currency_code=business_profile(db).currency_code, **data), "service_price")
