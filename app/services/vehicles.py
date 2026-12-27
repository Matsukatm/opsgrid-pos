"""Vehicle registration and ownership history."""
import re
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.session import utcnow
from app.models import Vehicle, VehicleOwnership
from app.services.common import DomainError, atomic, audit, lock, require_text


def normalize_registration(value: str) -> str:
    cleaned = re.sub(r"[^A-Z0-9]", "", (value or "").upper())
    if not 3 <= len(cleaned) <= 20:
        raise DomainError("Invalid registration number")
    return cleaned


@atomic
def register_vehicle(session: Session, registration_no: str, vehicle_type: str,
                     customer_id: int, actor_id: int) -> Vehicle:
    vehicle = Vehicle(registration_no=require_text(registration_no, "Registration")[:20],
                      registration_normalized=normalize_registration(registration_no),
                      vehicle_type=require_text(vehicle_type, "Vehicle type"))
    session.add(vehicle)
    session.flush()
    session.add(VehicleOwnership(vehicle_id=vehicle.id, customer_id=customer_id,
                                 started_at=utcnow(), recorded_by=actor_id))
    session.flush()
    return vehicle


@atomic
def transfer_ownership(session: Session, vehicle_id: int, new_customer_id: int, actor_id: int,
                       reason: str, effective_at: datetime | None = None) -> VehicleOwnership:
    lock(session, Vehicle, vehicle_id)
    moment = effective_at or utcnow()
    current = session.scalar(select(VehicleOwnership).where(
        VehicleOwnership.vehicle_id == vehicle_id,
        VehicleOwnership.ended_at.is_(None)).with_for_update())
    if current:
        if current.customer_id == new_customer_id:
            return current
        if moment < current.started_at:
            raise DomainError("Transfer predates the current ownership")
        current.ended_at = moment
        session.flush()
    owner = VehicleOwnership(vehicle_id=vehicle_id, customer_id=new_customer_id,
                             started_at=moment, recorded_by=actor_id,
                             change_reason=require_text(reason, "Reason"))
    session.add(owner)
    audit(session, actor_id, "vehicle.transfer", "vehicle", vehicle_id,
          after={"customer_id": new_customer_id}, reason=reason)
    session.flush()
    return owner
