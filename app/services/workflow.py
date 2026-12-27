"""Carpet and pickup workflow rules from section 10 of the specification."""
from decimal import ROUND_HALF_UP, Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db.session import utcnow
from app.models import (CarpetItem, CarpetMeasurement, CarpetStatusHistory, ConditionRecord,
                        ConditionRecordFile, PickupDispatch, PickupRequest)
from app.services.common import DomainError, atomic, audit, lock, require_setting, require_text
from app.services.numbering import next_number


@atomic
def add_measurement(session: Session, item_id: int, length_m: Decimal, width_m: Decimal,
                    actor_id: int, correction_reason: str | None = None) -> CarpetMeasurement:
    """Stores raw dimensions; the configured rule code records how billing rounds area."""
    for value in (length_m, width_m):
        if not isinstance(value, Decimal) or not value.is_finite() or value <= 0:
            raise DomainError("Dimensions must be positive Decimals")
        if value != value.quantize(Decimal("0.001")):
            raise DomainError("Dimensions allow at most three decimal places")
    item = lock(session, CarpetItem, item_id)
    revision = session.scalar(select(func.coalesce(func.max(CarpetMeasurement.revision_no), 0))
                              .where(CarpetMeasurement.carpet_item_id == item_id)) + 1
    if revision > 1 and not (correction_reason and correction_reason.strip()):
        raise DomainError("A correction reason is required")
    row = CarpetMeasurement(
        carpet_item_id=item_id, revision_no=revision, length_m=length_m, width_m=width_m,
        area_sqm=(length_m * width_m).quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP),
        rounding_rule_code=require_setting(session, "carpet.rounding_rule_code", str),
        measured_by=actor_id, correction_reason=correction_reason)
    session.add(row)
    item.measured_at = utcnow()
    session.flush()
    return row


def assert_ready_for_cleaning(session: Session, item_id: int,
                              require_evidence: bool = True) -> None:
    measured = session.scalar(select(CarpetMeasurement.id).where(
        CarpetMeasurement.carpet_item_id == item_id).limit(1))
    evidence = session.scalar(
        select(ConditionRecord.id)
        .join(ConditionRecordFile, ConditionRecordFile.condition_record_id == ConditionRecord.id)
        .where(ConditionRecord.carpet_item_id == item_id,
               ConditionRecord.record_type == "PRE_CLEANING").limit(1))
    if not measured or (require_evidence and not evidence):
        raise DomainError("A measurement and pre-cleaning photo evidence are required")


@atomic
def change_item_status(session: Session, item_id: int, to_status: str, actor_id: int,
                       reason: str | None = None,
                       waive_evidence: bool = False) -> CarpetItem:
    """waive_evidence: caller must have checked permission and supplied a reason."""
    item = lock(session, CarpetItem, item_id)
    if item.item_status == to_status:
        return item
    if to_status == "CLEANING":
        if waive_evidence:
            require_text(reason, "Reason")
            audit(session, actor_id, "carpet.evidence_waived", "carpet_item", item_id,
                  reason=reason)
        assert_ready_for_cleaning(session, item_id, require_evidence=not waive_evidence)
    session.add(CarpetStatusHistory(carpet_item_id=item.id, from_status=item.item_status,
                                    to_status=to_status, changed_by=actor_id, reason=reason))
    item.item_status = to_status
    if to_status == "READY":
        item.ready_at = utcnow()
    session.flush()
    return item


@atomic
def create_dispatch(session: Session, request_id: int, actor_id: int,
                    assigned_user_id: int | None = None) -> PickupDispatch:
    request = lock(session, PickupRequest, request_id)
    if request.availability_confirmed_at is None:
        raise DomainError("Customer availability has not been confirmed")
    dispatch = PickupDispatch(dispatch_ref=next_number(session, "DISPATCH"),
                              pickup_request_id=request.id, assigned_user_id=assigned_user_id,
                              dispatch_status="SCHEDULED", created_by=actor_id)
    session.add(dispatch)
    session.flush()
    return dispatch
