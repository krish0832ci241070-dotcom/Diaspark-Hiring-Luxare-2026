from unittest.mock import Mock

import pytest

from app.database.reset_super_admin_password import reset_super_admin_password
from app.security.password import verify_password


def test_reset_password_updates_only_super_admin_and_revokes_sessions():
    account_result = Mock()
    account_result.first.return_value = ("superadmin@example.com",)
    update_result = Mock()
    update_result.first.return_value = ("superadmin@example.com",)
    connection = Mock()
    connection.execute.side_effect = [
        account_result,
        update_result,
        Mock(),
    ]

    reset_super_admin_password(
        connection,
        email="SuperAdmin@example.com",
        password="a-strong-new-password",
    )

    update_parameters = connection.execute.call_args_list[1].args[1]
    assert update_parameters["email"] == "superadmin@example.com"
    assert verify_password(
        "a-strong-new-password",
        update_parameters["password_hash"],
    )
    assert connection.execute.call_count == 3


def test_reset_password_refuses_unknown_super_admin():
    account_result = Mock()
    account_result.first.return_value = None
    connection = Mock()
    connection.execute.return_value = account_result

    with pytest.raises(ValueError, match="No Super Admin account"):
        reset_super_admin_password(
            connection,
            email="unknown@example.com",
            password="a-strong-new-password",
        )

    assert connection.execute.call_count == 1


def test_reset_password_rejects_short_password_before_database_access():
    connection = Mock()

    with pytest.raises(ValueError, match="at least 12 characters"):
        reset_super_admin_password(
            connection,
            email="superadmin@example.com",
            password="short",
        )

    connection.execute.assert_not_called()
