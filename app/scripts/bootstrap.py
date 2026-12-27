"""Create the business profile and first owner.  python -m app.scripts.bootstrap"""
import getpass

from sqlalchemy import select

from app.core.security import hash_password
from app.db.session import session_scope
from app.models import BusinessProfile, Role, User, UserRole
from app.services.common import audit


def main() -> None:
    name = input("Business name: ").strip()
    phone = input("Business phone: ").strip()
    full_name = input("Owner full name: ").strip()
    username = input("Owner username: ").strip()
    password = getpass.getpass("Owner password (10+ characters): ")
    if not all((name, phone, full_name, username)) or len(password) < 10:
        raise SystemExit("All fields are required; password needs 10+ characters")
    if password != getpass.getpass("Repeat password: "):
        raise SystemExit("Passwords differ")
    with session_scope() as session:
        if session.scalar(select(User.id).limit(1)):
            raise SystemExit("Users already exist; bootstrap refused")
        role = session.scalar(select(Role).where(Role.role_code == "OWNER"))
        if role is None:
            raise SystemExit("Run the seeds first")
        if not session.scalar(select(BusinessProfile.id)):
            session.add(BusinessProfile(business_name=name, phone=phone))
        user = User(full_name=full_name, username=username, must_change_password=False,
                    password_hash=hash_password(password))
        session.add(user)
        session.flush()
        session.add(UserRole(user_id=user.id, role_id=role.id, assigned_by=user.id))
        audit(session, user.id, "install.bootstrap", "user", user.id)


if __name__ == "__main__":
    main()
