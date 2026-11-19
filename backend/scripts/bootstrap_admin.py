import argparse

from sqlalchemy import func

from app.database import SessionLocal
from app.models.role import Role
from app.models.user import User
from app.routers.auth import seed_default_roles


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Promote an existing local account to Admin."
    )
    parser.add_argument("--email", required=True, help="Email used to register the account")
    args = parser.parse_args()

    with SessionLocal() as db:
        seed_default_roles(db)
        user = (
            db.query(User)
            .filter(func.lower(User.email) == args.email.strip().lower())
            .first()
        )
        if user is None:
            parser.error("No registered account uses that email.")
        admin_role = db.query(Role).filter(Role.name == "Admin").one()
        user.role_id = admin_role.id
        db.commit()
        print(f"Admin role assigned to {user.email}. Log out and back in to refresh the role.")


if __name__ == "__main__":
    main()
