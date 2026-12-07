from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    database_url: str = "postgresql+asyncpg://postgres:postgres@localhost:5432/deribit"
    database_connect_timeout_seconds: float = 10
    database_pool_timeout_seconds: float = 30
    deribit_index_price_url: str = "https://deribit.com/api/v2/public/get_index_price"
    deribit_http_timeout_seconds: float = 10
    price_collection_interval_seconds: float = 60
    celery_task_soft_time_limit_seconds: int = 50
    celery_task_time_limit_seconds: int = 55
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


settings = Settings()
