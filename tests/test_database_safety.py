import pytest

from tests.database_safety import validate_test_database_url


@pytest.mark.parametrize("host", ["localhost", "127.0.0.1", "[::1]"])
def test_default_local_test_database_is_allowed(host):
    url = validate_test_database_url(
        f"postgresql+asyncpg://postgres:postgres@{host}:5433/deribit_test"
    )
    assert url.database == "deribit_test"


@pytest.mark.parametrize("name", ["deribit", "postgres", "template0", "template1", ""])
def test_application_and_system_databases_are_always_rejected(name):
    with pytest.raises(ValueError, match="Refusing"):
        validate_test_database_url(
            f"postgresql+asyncpg://postgres:postgres@localhost:5433/{name}", name
        )


@pytest.mark.parametrize(
    "url",
    [
        "not a database URL",
        "sqlite:///deribit_test",
        "postgresql://postgres:postgres@localhost:5433/deribit_test",
    ],
)
def test_invalid_or_non_async_postgresql_urls_are_rejected(url):
    with pytest.raises(ValueError):
        validate_test_database_url(url)


@pytest.mark.parametrize("host, name", [("localhost", "custom_test"), ("test-db", "deribit_test")])
def test_custom_database_requires_exact_confirmation(host, name):
    url = f"postgresql+asyncpg://postgres:postgres@{host}:5432/{name}"
    with pytest.raises(ValueError, match="TEST_DATABASE_CONFIRM_NAME"):
        validate_test_database_url(url)
    with pytest.raises(ValueError):
        validate_test_database_url(url, "wrong_name")
    assert validate_test_database_url(url, name).database == name
