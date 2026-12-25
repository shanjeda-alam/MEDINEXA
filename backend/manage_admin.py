"""Give or remove admin access from the server's command line. Used for the first admin.

    python manage_admin.py list
    python manage_admin.py grant  person@example.com
    python manage_admin.py revoke person@example.com

The person must already have an account with a confirmed email. No password is created here.
"""

import sys

from app import audit
from app.database import SessionLocal
from app.models import User


def main(argv: list[str]) -> int:
    if argv == ["list"]:
        with SessionLocal() as db:
            for user in db.query(User).filter(User.role == "admin").order_by(User.id):
                print(f"{user.id}  {user.email}")
        return 0
    if len(argv) != 2 or argv[0] not in ("grant", "revoke"):
        print(__doc__)
        return 2
    command, email = argv[0], argv[1].strip().lower()
    with SessionLocal() as db:
        user = db.query(User).filter(User.email == email).with_for_update().first()
        if user is None:
            print("No account uses this email. Register it on the website first.")
            return 1
        role = "admin" if command == "grant" else "patient"
        if user.role == role:
            print(f"Nothing to do: this account is already '{role}'.")
            return 0
        if user.role == "doctor":
            print("This is a doctor account. Use a separate account for admin work.")
            return 1
        if role == "admin" and (user.suspended_at or not user.email_verified):
            print("The account must be active and its email confirmed first.")
            return 1
        if input(f"Type the email again to {command} admin access: ").strip().lower() != email:
            print("The email did not match. Nothing was changed.")
            return 1
        before, user.role = user.role, role
        user.token_version = User.token_version + 1
        audit.record(db, "user.role_changed", actor_role="server", target_type="user",
                     target_id=user.id, before=before, after=role)
        db.commit()
        print(f"Done. {email} is now '{role}'. They must sign in again.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
