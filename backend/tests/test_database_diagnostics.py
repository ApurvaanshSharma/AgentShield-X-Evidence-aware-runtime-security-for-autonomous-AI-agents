"""Database diagnostics identify failure classes without logging private SQL."""

from contextlib import nullcontext

import pytest
from sqlalchemy.exc import OperationalError

from app.core.database import Database, DatabaseUnavailable


@pytest.mark.parametrize(
    "state,expected",
    [
        ("57014", "QUERY_CANCELLED"),
        ("55P03", "LOCK_NOT_AVAILABLE"),
        ("40P01", "DEADLOCK"),
        ("40001", "SERIALIZATION_FAILURE"),
        ("08006", "CONNECTION_FAILURE"),
        ("PRIVATE-CANARY", "UNCLASSIFIED"),
        (None, "UNCLASSIFIED"),
    ],
)
def test_database_diagnostic_category_is_safe_and_public_error_unchanged(
    caplog, state, expected
):
    class DriverFailure(Exception):
        sqlstate = state

    database = Database()
    database.session_factory = lambda: nullcontext(None)
    with pytest.raises(DatabaseUnavailable) as caught, database.session():
        raise OperationalError(
            "SELECT PRIVATE-CANARY",
            {"password": "PRIVATE-CANARY"},
            DriverFailure("PRIVATE-CANARY"),
        )
    assert caught.value.code == "DATABASE_UNAVAILABLE"
    assert "category=" + expected in caplog.text
    assert "PRIVATE-CANARY" not in caplog.text
    assert "SELECT" not in caplog.text and "password" not in caplog.text
