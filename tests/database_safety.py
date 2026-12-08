from sqlalchemy.engine import URL, make_url
from sqlalchemy.exc import ArgumentError


def validate_test_database_url(url: str, confirmation: str | None = None) -> URL:
    try:
        parsed = make_url(url)
    except ArgumentError:
        raise ValueError("Invalid TEST_DATABASE_URL") from None

    if parsed.drivername != "postgresql+asyncpg":
        raise ValueError("TEST_DATABASE_URL must use postgresql+asyncpg")
    if not parsed.database or parsed.database in {"deribit", "postgres", "template0", "template1"}:
        raise ValueError("Refusing to modify an application or system database")

    local = parsed.host in {"localhost", "127.0.0.1", "::1"}
    if not (local and parsed.database == "deribit_test") and confirmation != parsed.database:
        raise ValueError(
            "Non-default test database: set TEST_DATABASE_CONFIRM_NAME to the exact database "
            "name only after verifying that it is an isolated disposable test database"
        )
    return parsed
