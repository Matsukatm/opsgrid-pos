"""Reference data the backend adds. Run after seeds.reference. Inserts missing rows only.

Run manually:  python -m seeds.backend
"""
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.session import session_scope
from app.models import (BusinessSetting, NotificationTemplate, Permission, Role,
                        RolePermission)
from app.services.settings import DEFINITIONS

PERMISSIONS = {
    "carpet.status_override": "Correct carpet workflow status with a reason",
    "carpet.condition_override": "Allow cleaning without photo evidence",
    "notification.manage": "Manage messages and confirm notifications",
    "audit.view": "View the audit trail",
}
TEMPLATES = {
    "PICKUP_RECEIVED": "$business_name: request $request_ref received. We will call to confirm.",
    "QUOTATION": "$business_name: quotation $quotation_ref for order $order_ref is $currency $total.",
    "CARPET_READY": "$business_name: carpet $item_ref (order $order_ref) is ready.",
    "STORAGE_REMINDER": "$business_name: please collect order $order_ref by $grace_end to avoid "
                        "storage fees of $daily_fee per day.",
    "STORAGE_OVERDUE": "$business_name: storage fees of $daily_fee per day now apply to order "
                       "$order_ref.",
    "PAYMENT_RECEIVED": "$business_name: received $currency $amount. Receipt $payment_ref.",
    "BOOKING_REQUESTED": "$business_name: booking $booking_ref received.",
    "BOOKING_CHANGED": "$business_name: booking $booking_ref is now $status.",
    "VEHICLE_READY": "$business_name: vehicle $registration is ready (job $job_ref).",
    "OTP": "$business_name: your code is $code. It expires in 10 minutes. Do not share it.",
}


def seed(session: Session) -> None:
    owner = session.scalar(select(Role).where(Role.role_code == "OWNER"))
    if owner is None:
        raise RuntimeError("Run python -m seeds.reference first")
    for code, description in PERMISSIONS.items():
        permission = session.scalar(select(Permission).where(Permission.permission_code == code))
        if permission is None:
            permission = Permission(permission_code=code, description=description)
            session.add(permission)
            session.flush()
        if session.get(RolePermission, (owner.id, permission.id)) is None:
            session.add(RolePermission(role_id=owner.id, permission_id=permission.id))
    for key, (value_type, _, _) in DEFINITIONS.items():
        if not session.scalar(select(BusinessSetting.id).where(BusinessSetting.setting_key == key)):
            session.add(BusinessSetting(setting_key=key, setting_value=None,
                                        value_type=value_type))
    for code, body in TEMPLATES.items():
        if not session.scalar(select(NotificationTemplate.id).where(
                NotificationTemplate.template_code == code)):
            session.add(NotificationTemplate(template_code=code, channel_code="SMS",
                                             language_code="en", body_template=body))


if __name__ == "__main__":
    with session_scope() as db_session:
        seed(db_session)
