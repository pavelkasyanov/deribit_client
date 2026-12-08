from functools import lru_cache
from typing import Annotated, Self

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

POSTGRES_BIGINT_MAX = 2**63 - 1


class Settings(BaseSettings):
    supported_tickers: list[Annotated[str, Field(min_length=1, max_length=32)]] = Field(
        default_factory=lambda: ["btc_usd", "eth_usd"]
    )
    database_url: str = "postgresql+asyncpg://postgres:postgres@localhost:5432/deribit"
    database_connect_timeout_seconds: float = Field(default=10, gt=0, allow_inf_nan=False)
    database_pool_timeout_seconds: float = Field(default=30, gt=0, allow_inf_nan=False)
    api_default_page_size: int = Field(default=100, gt=0, le=POSTGRES_BIGINT_MAX)
    api_max_page_size: int = Field(default=1000, gt=0, le=POSTGRES_BIGINT_MAX)
    api_max_offset: int = Field(default=100_000, ge=0, le=POSTGRES_BIGINT_MAX)
    healthcheck_url: str = "http://127.0.0.1:8001/health/ready"
    healthcheck_timeout_seconds: float = Field(default=5, gt=0, allow_inf_nan=False)
    price_staleness_threshold_seconds: float = Field(default=180, gt=0, allow_inf_nan=False)
    deribit_url: str = "https://deribit.com"
    deribit_http_timeout_seconds: float = Field(default=10, gt=0, allow_inf_nan=False)
    deribit_retry_attempts: int = Field(default=3, ge=1)
    deribit_retry_backoff_seconds: float = Field(default=0.5, ge=0, allow_inf_nan=False)
    deribit_max_concurrent_requests: int = Field(default=10, ge=1, le=20)
    price_collection_interval_seconds: float = Field(default=60, gt=0, allow_inf_nan=False)
    celery_filesystem_dir: str = "/var/run/celery"
    celery_task_soft_time_limit_seconds: int = Field(default=50, gt=0)
    celery_task_time_limit_seconds: int = Field(default=55, gt=0)
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    @field_validator("supported_tickers")
    @classmethod
    def validate_supported_tickers(cls, tickers: list[str]) -> list[str]:
        normalized = [ticker.strip().lower() for ticker in tickers]
        if not normalized or any(not ticker for ticker in normalized):
            raise ValueError("supported_tickers must contain non-empty ticker names")
        if len(normalized) != len(set(normalized)):
            raise ValueError("supported_tickers must not contain duplicates")
        return normalized

    @model_validator(mode="after")
    def validate_task_time_limits(self) -> Self:
        if self.celery_task_soft_time_limit_seconds >= self.celery_task_time_limit_seconds:
            raise ValueError(
                "celery_task_time_limit_seconds must be greater than "
                "celery_task_soft_time_limit_seconds"
            )
        return self

    @model_validator(mode="after")
    def validate_page_sizes(self) -> Self:
        if self.api_default_page_size > self.api_max_page_size:
            raise ValueError("api_default_page_size must not exceed api_max_page_size")
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()
