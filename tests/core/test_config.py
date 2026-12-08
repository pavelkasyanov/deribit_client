import os

import pytest
from pydantic import ValidationError

from app.core.config import Settings


@pytest.fixture(autouse=True)
def isolated_settings_environment(monkeypatch):
    for name in tuple(os.environ):
        if name.lower() in Settings.model_fields:
            monkeypatch.delenv(name)


def test_supported_tickers_are_normalized():
    settings = Settings(_env_file=None, supported_tickers=[" BTC_USD ", "Eth_Usd"])

    assert settings.supported_tickers == ["btc_usd", "eth_usd"]


@pytest.mark.parametrize(
    "tickers",
    [[], ["btc_usd", "  "], ["BTC_USD", "btc_usd"], ["x" * 33]],
)
def test_invalid_supported_tickers_are_rejected(tickers):
    with pytest.raises(ValidationError):
        Settings(_env_file=None, supported_tickers=tickers)


@pytest.mark.parametrize(
    "field",
    [
        "database_connect_timeout_seconds",
        "database_pool_timeout_seconds",
        "deribit_http_timeout_seconds",
        "price_collection_interval_seconds",
        "healthcheck_timeout_seconds",
        "price_staleness_threshold_seconds",
    ],
)
@pytest.mark.parametrize("value", [0, -1, float("nan"), float("inf"), float("-inf")])
def test_invalid_durations_are_rejected(field, value):
    with pytest.raises(ValidationError, match=field):
        Settings(_env_file=None, **{field: value})


@pytest.mark.parametrize(
    "field",
    ["celery_task_soft_time_limit_seconds", "celery_task_time_limit_seconds"],
)
@pytest.mark.parametrize("value", [0, -1])
def test_non_positive_task_time_limits_are_rejected(field, value):
    with pytest.raises(ValidationError, match=field):
        Settings(_env_file=None, **{field: value})


@pytest.mark.parametrize("value", [-1, float("nan"), float("inf"), float("-inf")])
def test_invalid_retry_backoff_is_rejected(value):
    with pytest.raises(ValidationError, match="deribit_retry_backoff_seconds"):
        Settings(_env_file=None, deribit_retry_backoff_seconds=value)


@pytest.mark.parametrize("soft_limit, hard_limit", [(55, 55), (60, 55)])
def test_soft_time_limit_must_be_less_than_hard_limit(soft_limit, hard_limit):
    with pytest.raises(ValidationError, match="must be greater than"):
        Settings(
            _env_file=None,
            celery_task_soft_time_limit_seconds=soft_limit,
            celery_task_time_limit_seconds=hard_limit,
        )


def test_defaults_are_valid():
    settings = Settings(_env_file=None)

    assert settings.celery_task_soft_time_limit_seconds < settings.celery_task_time_limit_seconds
    assert settings.healthcheck_url == "http://127.0.0.1:8001/health/ready"


def test_positive_fractional_durations_and_zero_backoff_are_accepted():
    settings = Settings(
        _env_file=None,
        database_connect_timeout_seconds=0.1,
        database_pool_timeout_seconds=0.2,
        deribit_http_timeout_seconds=0.3,
        price_collection_interval_seconds=0.4,
        deribit_retry_backoff_seconds=0,
        celery_task_soft_time_limit_seconds=1,
        celery_task_time_limit_seconds=2,
    )

    assert settings.database_connect_timeout_seconds == 0.1
    assert settings.database_pool_timeout_seconds == 0.2
    assert settings.deribit_http_timeout_seconds == 0.3
    assert settings.price_collection_interval_seconds == 0.4
    assert settings.deribit_retry_backoff_seconds == 0


@pytest.mark.parametrize(
    "name, value",
    [
        ("DERIBIT_HTTP_TIMEOUT_SECONDS", "-1"),
        ("PRICE_COLLECTION_INTERVAL_SECONDS", "0"),
        ("DERIBIT_RETRY_BACKOFF_SECONDS", "nan"),
    ],
)
def test_invalid_environment_values_are_rejected(monkeypatch, name, value):
    monkeypatch.setenv(name, value)

    with pytest.raises(ValidationError, match=name.lower()):
        Settings(_env_file=None)


def test_task_time_limits_from_environment_are_validated(monkeypatch):
    monkeypatch.setenv("CELERY_TASK_SOFT_TIME_LIMIT_SECONDS", "60")
    monkeypatch.setenv("CELERY_TASK_TIME_LIMIT_SECONDS", "55")

    with pytest.raises(ValidationError, match="must be greater than"):
        Settings(_env_file=None)


@pytest.mark.parametrize("field", ["api_default_page_size", "api_max_page_size"])
@pytest.mark.parametrize("value", [0, -1])
def test_non_positive_page_sizes_are_rejected(field, value):
    with pytest.raises(ValidationError, match=field):
        Settings(_env_file=None, **{field: value})


def test_default_page_size_cannot_exceed_maximum():
    with pytest.raises(ValidationError, match="api_default_page_size must not exceed"):
        Settings(_env_file=None, api_default_page_size=101, api_max_page_size=100)


@pytest.mark.parametrize("default, maximum", [(10, 20), (10, 10)])
def test_valid_page_sizes_from_environment_are_accepted(monkeypatch, default, maximum):
    monkeypatch.setenv("API_DEFAULT_PAGE_SIZE", str(default))
    monkeypatch.setenv("API_MAX_PAGE_SIZE", str(maximum))

    settings = Settings(_env_file=None)

    assert settings.api_default_page_size == default
    assert settings.api_max_page_size == maximum


@pytest.mark.parametrize("field", ["api_max_offset", "api_default_page_size", "api_max_page_size"])
def test_pagination_values_must_fit_postgresql_bigint(field):
    with pytest.raises(ValidationError, match=field):
        Settings(_env_file=None, **{field: 2**63})


def test_maximum_offset_is_non_negative():
    with pytest.raises(ValidationError, match="api_max_offset"):
        Settings(_env_file=None, api_max_offset=-1)
    assert Settings(_env_file=None, api_max_offset=0).api_max_offset == 0
