"""Unauthenticated workflows. Private data needs a phone verified by one-time code."""
import secrets
from datetime import datetime, timedelta

from fastapi import Depends, Header, Request
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.carwash import Selection
from app.api.common import (client_ip, get_db, module_active, naive_utc, phone_e164, router,
                            row)
from app.api.customers import create_customer
from app.api.pickup import PickupIn, create_request
from app.core import security
from app.core.errors import ApiError, error_response
from app.core.ratelimit import limit
from app.db.session import utcnow
from app.models import (CarpetItem, CarpetOrder, CustomerPhone, PublicVerificationToken, Service,
                        ServicePrice, Vehicle, VehicleOwnership)
from app.services import carwash, notifications, vehicles

public = router("/public", "public")


def issue_code(db: Session, phone: str, purpose: str, subject: str, subject_id: int,
               code: str) -> None:
    token = PublicVerificationToken(
        subject_type=subject, subject_id=subject_id, phone_e164=phone, purpose=purpose,
        token_hash=security.token_digest(f"{phone}:{code}"),
        expires_at=utcnow() + timedelta(minutes=10))
    db.add(token)
    db.flush()
    notifications.enqueue(db, f"otp:{token.id}", "OTP", {"code": code}, phone=phone)


def consume_code(db: Session, phone: str, purpose: str, subject: str, subject_id: int,
                 code: str) -> bool:
    """Only the newest code counts; five wrong guesses burn it."""
    token = db.scalar(select(PublicVerificationToken).where(
        PublicVerificationToken.phone_e164 == phone,
        PublicVerificationToken.purpose == purpose,
        PublicVerificationToken.subject_type == subject,
        PublicVerificationToken.subject_id == subject_id)
        .order_by(PublicVerificationToken.id.desc()).limit(1).with_for_update())
    if (not token or token.consumed_at or token.expires_at <= utcnow()
            or token.attempt_count >= 5):
        return False
    token.attempt_count += 1
    if not security.constant_equal(security.token_digest(f"{phone}:{code}"), token.token_hash):
        return False
    token.consumed_at = utcnow()
    return True


class OtpRequest(BaseModel):
    phone: str


class OtpVerify(BaseModel):
    phone: str
    code: str = Field(pattern=r"^\d{6}$")


class PublicBooking(BaseModel):
    full_name: str = Field(min_length=1, max_length=150)
    registration_no: str = Field(max_length=20)
    vehicle_type: str = Field(max_length=40)
    start: datetime
    services: list[Selection] = Field(min_length=1, max_length=10)
    instructions: str | None = Field(None, max_length=1000)


def verified_phone(x_phone_token: str = Header(...)) -> str:
    claims = security.unsign(x_phone_token, "phone")
    if not claims:
        raise ApiError(401, "unverified", "Verify your phone number")
    return claims["phone"]


@public.post("/pickup-requests", status_code=201)
def pickup(body: PickupIn, request: Request, db: Session = Depends(get_db)):
    if not module_active(db, "PICKUP_DELIVERY"):
        raise ApiError(404, "not_found", "Not available")
    limit("public-pickup", client_ip(request), 5, 3600)
    created = create_request(db, body.model_copy(update={"customer_id": None}), None)
    return {"request_ref": created.request_ref, "status": created.status}


@public.post("/otp", status_code=202)
def otp(body: OtpRequest, request: Request, db: Session = Depends(get_db)):
    phone = phone_e164(body.phone)
    limit("otp-ip", client_ip(request), 10, 3600)
    limit("otp-phone", phone, 3, 900)
    issue_code(db, phone, "ACCESS", "phone", 0, f"{secrets.randbelow(10**6):06d}")
    return {"status": "sent_if_possible"}


@public.post("/otp/verify")
def otp_verify(body: OtpVerify, request: Request, db: Session = Depends(get_db)):
    phone = phone_e164(body.phone)
    limit("otp-verify", client_ip(request), 30, 900)
    if not consume_code(db, phone, "ACCESS", "phone", 0, body.code):
        return error_response(401, "invalid_code", "The code is wrong or expired")
    return {"phone_token": security.sign({"phone": phone}, "phone", 30)}


@public.get("/tracking")
def tracking(phone: str = Depends(verified_phone), db: Session = Depends(get_db)):
    owners = select(CustomerPhone.customer_id).where(CustomerPhone.phone_e164 == phone)
    found = db.scalars(select(CarpetOrder).where(CarpetOrder.customer_id.in_(owners))
                       .order_by(CarpetOrder.id.desc()).limit(20)).all()
    return [{"order_ref": o.order_ref, "status": o.order_status,
             "items": [{"item_ref": i.item_ref, "status": i.item_status} for i in db.scalars(
                 select(CarpetItem).where(CarpetItem.carpet_order_id == o.id))]}
            for o in found]


@public.get("/services")
def price_list(db: Session = Depends(get_db)):
    now = utcnow()
    query = (select(Service, ServicePrice).join(ServicePrice, ServicePrice.service_id == Service.id)
             .where(Service.is_active.is_(True), ServicePrice.is_public.is_(True),
                    ServicePrice.effective_from <= now,
                    (ServicePrice.effective_to.is_(None)) | (ServicePrice.effective_to > now)))
    return [{"service_id": s.id, "name": s.name, "module": s.module_code,
             "amount": row(p)["amount"], "rate_per_sqm": row(p)["rate_per_sqm"],
             "currency": p.currency_code}
            for s, p in db.execute(query) if module_active(db, s.module_code)]


@public.post("/bookings", status_code=201)
def booking(body: PublicBooking, phone: str = Depends(verified_phone),
            db: Session = Depends(get_db)):
    if not module_active(db, "CAR_WASH"):
        raise ApiError(404, "not_found", "Not available")
    limit("public-booking", phone, 5, 3600)
    customer_id = db.scalar(select(CustomerPhone.customer_id)
                            .where(CustomerPhone.phone_e164 == phone)
                            .order_by(CustomerPhone.is_primary.desc(), CustomerPhone.id).limit(1))
    if customer_id is None:
        customer_id = create_customer(db, body.full_name, phone, None).id
    vehicle = db.scalar(select(Vehicle).where(
        Vehicle.registration_normalized
        == vehicles.normalize_registration(body.registration_no)))
    if vehicle is None:
        # recorded_by must be a real user: attribute public registrations to the first owner.
        vehicle = vehicles.register_vehicle(db, body.registration_no, body.vehicle_type,
                                            customer_id, _system_actor(db))
    elif not db.scalar(select(VehicleOwnership.id).where(
            VehicleOwnership.vehicle_id == vehicle.id,
            VehicleOwnership.customer_id == customer_id,
            VehicleOwnership.ended_at.is_(None))):
        raise ApiError(409, "contact_us", "Please contact us to book this vehicle")
    created = carwash.create_booking(
        db, customer_id, vehicle.id, naive_utc(body.start),
        [(s.service_id, s.quantity) for s in body.services], "ONLINE", None, body.instructions)
    return {"booking_ref": created.booking_ref, "status": created.status}


def _system_actor(db: Session) -> int:
    from app.models import Role, User, UserRole
    found = db.scalar(select(User.id).join(UserRole, UserRole.user_id == User.id)
                      .join(Role, Role.id == UserRole.role_id)
                      .where(Role.role_code == "OWNER", User.is_active.is_(True))
                      .order_by(User.id).limit(1))
    if found is None:
        raise ApiError(503, "not_ready", "The installation has no owner account")
    return found
