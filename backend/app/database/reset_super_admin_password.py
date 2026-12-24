import getpass
import sys

from email_validator import EmailNotValidError, validate_email
from sqlalchemy import text
from sqlalchemy.engine import Connection
from sqlalchemy.exc import SQLAlchemyError

from app.database.session import engine
from app.security.password import hash_password


def reset_super_admin_password(
    connection: Connection,
    *,
    email: str,
    password: str,
) -> None:
    if len(password) < 12:
        raise ValueError("Use a password with at least 12 characters.")

    normalized_email = email.strip().lower()
    account = connection.execute(
        text(
            """
            SELECT TOP (1) u.email
            FROM dbo.users AS u
            JOIN dbo.roles AS r ON r.id = u.role_id
            WHERE LOWER(u.email) = :email AND r.name = N'SUPER_ADMIN'
            """
        ),
        {"email": normalized_email},
    ).first()
    if account is None:
        raise ValueError("No Super Admin account matches that email.")

    updated = connection.execute(
        text(
            """
            UPDATE dbo.users
            SET password_hash = :password_hash,
                updated_at = SYSUTCDATETIME()
            OUTPUT inserted.email
            WHERE LOWER(email) = :email
              AND role_id = (SELECT id FROM dbo.roles WHERE name = N'SUPER_ADMIN')
            """
        ),
        {
            "email": normalized_email,
            "password_hash": hash_password(password),
        },
    ).first()
    if updated is None:
        raise RuntimeError("The Super Admin password was not updated.")

    connection.execute(
        text(
            """
            UPDATE sessions
            SET is_active = 0,
                revoked_at = COALESCE(revoked_at, SYSUTCDATETIME()),
                updated_at = SYSUTCDATETIME()
            FROM dbo.user_sessions AS sessions
            JOIN dbo.users AS users ON users.id = sessions.user_id
            JOIN dbo.roles AS roles ON roles.id = users.role_id
            WHERE LOWER(users.email) = :email
              AND roles.name = N'SUPER_ADMIN'
            """
        ),
        {"email": normalized_email},
    )


def main() -> int:
    try:
        email = validate_email(
            input("Super Admin email: ").strip(),
            check_deliverability=False,
        ).normalized.lower()
    except EmailNotValidError:
        print("Enter a valid email address.", file=sys.stderr)
        return 1

    password = getpass.getpass("New password (minimum 12 characters): ")
    confirmation = getpass.getpass("Confirm new password: ")
    if password != confirmation:
        print("Passwords do not match.", file=sys.stderr)
        return 1
    if len(password) < 12:
        print("Use a password with at least 12 characters.", file=sys.stderr)
        return 1

    try:
        with engine.begin() as connection:
            database_name = connection.execute(text("SELECT DB_NAME()")).scalar_one()
            if database_name != "DiasparkHiring":
                print(
                    f"Connected database is {database_name!r}; expected 'DiasparkHiring'.",
                    file=sys.stderr,
                )
                return 1
            reset_super_admin_password(
                connection,
                email=email,
                password=password,
            )
    except ValueError as exc:
        print(str(exc), file=sys.stderr)
        return 1
    except SQLAlchemyError as exc:
        print(f"Database operation failed: {type(exc).__name__}.", file=sys.stderr)
        return 1

    print("Super Admin password updated; existing sessions were revoked.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
