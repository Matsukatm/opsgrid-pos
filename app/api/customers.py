"""Customers, addresses, preferences, timeline and private files."""
import uuid
from decimal import Decimal

from fastapi import Depends
from pydantic import BaseModel, Field
from sqlalchemy import or_, select, update
from sqlalchemy.orm import Session

from app.api.common import (current_user, fetch, get_db, page, phone_e164, require, router, row,
                            rows)
from app.core import security
from app.core.app_config import config
from app.core.errors import ApiError
from app.integrations import storage_s3
from app.models import (CarpetOrder, CarWashBooking, Customer, CustomerAddress,
                        CustomerContactPreference, CustomerPhone, FileAsset, Invoice,
                        NotificationOutbox, Payment, ServiceJob, User)
from app.services.common import DomainError, audit
from app.services.numbering import next_number
from app.services.payments import payment_state

customers = router("/customers", "customers")
files = router("/files", "files")
manage = require("customer.manage")
MIME = {"image/jpeg": (b"\xff\xd8\xff",), "image/png": (b"\x89PNG",),
        "image/webp": (b"RIFF",), "application/pdf": (b"%PDF",)}


class NewCustomer(BaseModel):
    full_name: str = Field(min_length=1, max_length=150)
    phone: str
    email: str | None = Field(None, max_length=254)
    notes: str | None = None
    allow_duplicate: bool = False


class CustomerPatch(BaseModel):
    full_name: str | None = Field(None, min_length=1, max_length=150)
    email: str | None = Field(None, max_length=254)
    notes: str | None = None
    is_active: bool | None = None


class PhoneIn(BaseModel):
    phone: str
    label: str | None = Field(None, max_length=40)
    is_primary: bool = False


class AddressIn(BaseModel):
    label: str | None = Field(None, max_length=40)
    address_text: str = Field(min_length=1)
    landmark: str | None = Field(None, max_length=255)
    latitude: Decimal | None = Field(None, ge=-90, le=90)
    longitude: Decimal | None = Field(None, ge=-180, le=180)
    is_default: bool = False


class Preference(BaseModel):
    operational_allowed: bool
    marketing_allowed: bool


def create_customer(db: Session, name: str, phone: str, actor_id: int | None,
                    email: str | None = None, notes: str | None = None) -> Customer:
    customer = Customer(customer_ref=next_number(db, "CUSTOMER"), full_name=name.strip(),
                        email=email, notes=notes)
    db.add(customer)
    db.flush()
    db.add(CustomerPhone(customer_id=customer.id, phone_e164=phone, is_primary=True))
    audit(db, actor_id, "customer.create", "customer", customer.id)
    db.flush()
    return customer


@customers.get("")
def search(q: str = "", page_no: int = 1, _: User = Depends(current_user),
           db: Session = Depends(get_db)):
    query = select(Customer).order_by(Customer.full_name)
    if q.strip():
        term = q.strip()
        digits = term.lstrip("+0")
        conditions = [Customer.full_name.contains(term, autoescape=True),
                      Customer.customer_ref == term,
                      Customer.id.in_(select(CarpetOrder.customer_id)
                                      .where(CarpetOrder.order_ref == term))]
        if digits.isdigit() and len(digits) >= 6:
            conditions.append(Customer.id.in_(select(CustomerPhone.customer_id).where(
                CustomerPhone.phone_e164.contains(digits))))
        query = query.where(or_(*conditions))
    return page(db, query, page_no)


@customers.post("", status_code=201)
def create(body: NewCustomer, db: Session = Depends(get_db), actor: User = Depends(manage)):
    phone = phone_e164(body.phone)
    if not body.allow_duplicate and db.scalar(
            select(CustomerPhone.id).where(CustomerPhone.phone_e164 == phone).limit(1)):
        raise ApiError(409, "possible_duplicate", "A customer already has this phone number")
    return row(create_customer(db, body.full_name, phone, actor.id, body.email, body.notes))


@customers.get("/{customer_id}")
def detail(customer_id: int, _: User = Depends(current_user), db: Session = Depends(get_db)):
    found = fetch(db, Customer, customer_id)
    child = lambda model: rows(db.scalars(select(model).where(model.customer_id == customer_id)))
    return {**row(found), "phones": child(CustomerPhone), "addresses": child(CustomerAddress),
            "preferences": child(CustomerContactPreference)}


@customers.patch("/{customer_id}")
def patch(customer_id: int, body: CustomerPatch, db: Session = Depends(get_db),
          actor: User = Depends(manage)):
    found = fetch(db, Customer, customer_id)
    before = {"full_name": found.full_name, "email": found.email, "is_active": found.is_active}
    changes = body.model_dump(exclude_unset=True)
    for key, new in changes.items():
        if new is None and key in ("full_name", "is_active"):
            continue
        setattr(found, key, new)
    audit(db, actor.id, "customer.update", "customer", found.id, before=before,
          after={k: v for k, v in changes.items() if k != "notes"})
    db.flush()
    db.refresh(found)
    return row(found)


@customers.post("/{customer_id}/phones", status_code=201)
def add_phone(customer_id: int, body: PhoneIn, db: Session = Depends(get_db),
              actor: User = Depends(manage)):
    fetch(db, Customer, customer_id)
    if body.is_primary:
        db.execute(update(CustomerPhone).where(CustomerPhone.customer_id == customer_id)
                   .values(is_primary=False))
    phone = CustomerPhone(customer_id=customer_id, phone_e164=phone_e164(body.phone),
                          label=body.label, is_primary=body.is_primary)
    db.add(phone)
    db.flush()
    audit(db, actor.id, "customer.phone_add", "customer", customer_id)
    return row(phone)


@customers.post("/{customer_id}/addresses", status_code=201)
def add_address(customer_id: int, body: AddressIn, db: Session = Depends(get_db),
                actor: User = Depends(manage)):
    fetch(db, Customer, customer_id)
    if body.is_default:
        db.execute(update(CustomerAddress).where(CustomerAddress.customer_id == customer_id)
                   .values(is_default=False))
    address = CustomerAddress(customer_id=customer_id, **body.model_dump())
    db.add(address)
    db.flush()
    audit(db, actor.id, "customer.address_add", "customer", customer_id)
    return row(address)


@customers.put("/{customer_id}/preferences/sms")
def preference(customer_id: int, body: Preference, db: Session = Depends(get_db),
               actor: User = Depends(manage)):
    fetch(db, Customer, customer_id)
    found = db.scalar(select(CustomerContactPreference).where(
        CustomerContactPreference.customer_id == customer_id,
        CustomerContactPreference.channel_code == "SMS"))
    if found is None:
        found = CustomerContactPreference(customer_id=customer_id, channel_code="SMS")
        db.add(found)
    found.operational_allowed = body.operational_allowed
    found.marketing_allowed = body.marketing_allowed
    audit(db, actor.id, "customer.consent", "customer", customer_id, after=body.model_dump())
    db.flush()
    db.refresh(found)
    return row(found)


@customers.get("/{customer_id}/timeline")
def timeline(customer_id: int, _: User = Depends(current_user), db: Session = Depends(get_db)):
    fetch(db, Customer, customer_id)

    def latest(model, order):
        return db.scalars(select(model).where(model.customer_id == customer_id)
                          .order_by(order.desc()).limit(50)).all()

    invoices = latest(Invoice, Invoice.id)
    return {"carpet_orders": rows(latest(CarpetOrder, CarpetOrder.id)),
            "bookings": rows(latest(CarWashBooking, CarWashBooking.id)),
            "service_jobs": rows(latest(ServiceJob, ServiceJob.id)),
            "invoices": [{**row(i), **(payment_state(db, i) if i.status == "ISSUED" else {})}
                         for i in invoices],
            "payments": rows(latest(Payment, Payment.id)),
            "notifications": [{"template_code": n.template_code, "status": n.status,
                               "created_at": row(n)["created_at"]}
                              for n in latest(NotificationOutbox, NotificationOutbox.id)]}


class UploadRequest(BaseModel):
    filename: str = Field(min_length=1, max_length=255)
    mime_type: str
    size_bytes: int = Field(gt=0)


class UploadConfirm(BaseModel):
    ticket: str


uploader = require("carpet.measure", "carpet.process", "order.release", "settings.manage")


@files.post("/upload-url")
def upload_url(body: UploadRequest, user: User = Depends(uploader)):
    if body.mime_type not in MIME or body.size_bytes > config().max_upload_bytes:
        raise DomainError("File type or size is not allowed")
    key = f"uploads/{uuid.uuid4().hex}"
    ticket = security.sign({"key": key, "mime": body.mime_type, "size": body.size_bytes,
                            "name": body.filename, "uid": user.id}, "upload", 15)
    return {"url": storage_s3.upload_url(key, body.mime_type, body.size_bytes),
            "method": "PUT", "headers": {"Content-Type": body.mime_type}, "ticket": ticket}


@files.post("", status_code=201)
def confirm_upload(body: UploadConfirm, db: Session = Depends(get_db),
                   user: User = Depends(uploader)):
    claims = security.unsign(body.ticket, "upload")
    if not claims or claims["uid"] != user.id:
        raise DomainError("Invalid or expired upload ticket")
    size, mime, digest, head = storage_s3.inspect_object(claims["key"])
    if (size != claims["size"] or mime != claims["mime"]
            or not head.startswith(MIME[claims["mime"]])):
        raise DomainError("Uploaded file does not match the request")
    asset = FileAsset(storage_provider="s3", bucket_name=config().s3_bucket,
                      object_key=claims["key"], original_filename=claims["name"],
                      mime_type=mime, size_bytes=size, checksum_sha256=digest,
                      uploaded_by=user.id)
    db.add(asset)
    db.flush()
    return row(asset)


@files.get("/{file_id}/download-url")
def download(file_id: int, db: Session = Depends(get_db), _: User = Depends(uploader)):
    return {"url": storage_s3.download_url(fetch(db, FileAsset, file_id).object_key),
            "expires_in": storage_s3.URL_SECONDS}
