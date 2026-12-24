import getpass
import sys

from email_validator import EmailNotValidError, validate_email
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.database.seed import ensure_rbac_configuration
from app.database.session import SessionLocal, engine
from app.models.auth import User
from app.security.password import hash_password


def create_initial_super_admin(
    db: Session,
    *,
    full_name: str,
    email: str,
    password: str,
) -> User:
    full_name = full_name.strip()
    if not full_name:
        raise ValueError("Full name cannot be empty.")

    try:
        normalized_email = validate_email(
            email.strip(), check_deliverability=False
        ).normalized.lower()
    except EmailNotValidError as exc:
        raise ValueError("Enter a valid email address.") from exc

    if len(password) < 12:
        raise ValueError("Use a password with at least 12 characters.")
    if db.query(User).count():
        raise ValueError("Bootstrap is allowed only when the users table is empty.")

    try:
        roles_by_name = ensure_rbac_configuration(db)
        admin = User(
            role_id=roles_by_name["SUPER_ADMIN"].id,
            full_name=full_name,
            email=normalized_email,
            password_hash=hash_password(password),
            account_status="ACTIVE",
            is_active=True,
        )
        db.add(admin)
        db.commit()
        return admin
    except Exception:
        db.rollback()
        raise


def main() -> int:
    settings = get_settings()
    if settings.AUTO_SEED_ON_STARTUP:
        print(
            "Set AUTO_SEED_ON_STARTUP=false in backend/.env before bootstrapping "
            "to prevent demo data from being seeded.",
            file=sys.stderr,
        )
        return 1

    with engine.connect() as connection:
        database_name = connection.execute(text("SELECT DB_NAME()")).scalar_one()
        if database_name != "DiasparkHiring":
            print(
                f"Connected database is {database_name!r}; expected 'DiasparkHiring'.",
                file=sys.stderr,
            )
            return 1

        missing_tables = connection.execute(
            text(
                """
                SELECT required.name
                FROM (VALUES (N'roles'), (N'permissions'),
                             (N'role_permissions'), (N'users')) AS required(name)
                WHERE OBJECT_ID(N'dbo.' + required.name, N'U') IS NULL
                """
            )
        ).scalars().all()
        if missing_tables:
            print(
                "Run schema.sql and the required migrations first; missing tables: "
                + ", ".join(missing_tables),
                file=sys.stderr,
            )
            return 1

    full_name = input("Initial Super Admin full name: ").strip()
    email = input("Initial Super Admin email: ").strip()
    password = getpass.getpass("Password (minimum 12 characters): ")
    confirmation = getpass.getpass("Confirm password: ")
    if password != confirmation:
        print("Passwords do not match.", file=sys.stderr)
        return 1

    db = SessionLocal()
    try:
        create_initial_super_admin(
            db,
            full_name=full_name,
            email=email,
            password=password,
        )
    except ValueError as exc:
        print(str(exc), file=sys.stderr)
        return 1
    finally:
        db.close()

    print("Initial Super Admin and application roles created; no demo records were seeded.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
