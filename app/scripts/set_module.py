"""Vendor-only entitlement control.  python -m app.scripts.set_module CARPET on [package]"""
import sys

from sqlalchemy import select

from app.db.session import session_scope, utcnow
from app.models import ModuleEntitlement
from app.services.common import audit


def main(args: list[str]) -> None:
    if len(args) < 2 or args[0] not in ("CARPET", "CAR_WASH", "PICKUP_DELIVERY") or args[1] not in ("on", "off"):
        raise SystemExit(__doc__)
    with session_scope() as session:
        row = session.scalar(select(ModuleEntitlement).where(
            ModuleEntitlement.module_code == args[0], ModuleEntitlement.feature_code == ""))
        if row is None:
            raise SystemExit("Run the seeds first")
        row.is_enabled = args[1] == "on"
        row.package_code = args[2] if len(args) > 2 else row.package_code
        row.activated_at = utcnow() if row.is_enabled else row.activated_at
        audit(session, None, "module.set", "module_entitlement", row.id,
              after={"enabled": row.is_enabled})


if __name__ == "__main__":
    main(sys.argv[1:])
