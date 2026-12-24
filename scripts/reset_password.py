"""Set a new password when someone, usually the owner, can no longer sign in.

Works on the database in DATABASE_URL and signs that person out of every phone.
"""
import getpass
import os
import sys

# Add parent directory to path so app modules are resolved
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from pydantic import TypeAdapter, ValidationError
from sqlalchemy.engine import make_url

from app.core.config import settings
from app.db.session import SessionLocal
from app.repositories.user import UserRepository
from app.schemas.user import NewPassword
from app.services.auth_service import AuthService


def reset_password(db, email: str, password: str) -> None:
    try:
        TypeAdapter(NewPassword).validate_python(password)
    except ValidationError as exc:
        sys.exit(exc.errors()[0]["msg"])
    user = UserRepository(db).get_by_email(email)
    if not user:
        sys.exit("No user has this email. Nothing was changed.")
    AuthService(db).set_password(user, password)


def main():
    url = make_url(settings.sync_database_url)
    print(f"Database: {url.host or url.database}")
    email = input("Email: ")
    password = getpass.getpass("New password: ")
    if password != getpass.getpass("New password again: "):
        sys.exit("The passwords are different. Nothing was changed.")
    with SessionLocal() as db:
        reset_password(db, email, password)
    print("Password changed. Every phone using the old one is signed out.")


if __name__ == "__main__":
    main()
