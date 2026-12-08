import asyncio
import logging
import math
from collections.abc import Mapping
from typing import Any

import aiohttp
from tenacity import (
    before_sleep_log,
    retry,
    retry_if_exception,
    stop_after_attempt,
    wait_random_exponential,
)

from app.core.config import get_settings
from app.core.errors import DeribitClientError

logger = logging.getLogger(__name__)


RETRYABLE_HTTP_STATUSES = frozenset(
    {
        408,
        429,
        500,
        502,
        503,
        504,
    }
)


def is_retryable_error(error: BaseException) -> bool:
    if isinstance(error, aiohttp.ClientResponseError):
        return error.status in RETRYABLE_HTTP_STATUSES

    return isinstance(
        error,
        (
            aiohttp.ClientConnectionError,
            aiohttp.ClientPayloadError,
            asyncio.TimeoutError,
        ),
    )


class DeribitClient:
    index_price_path = "/api/v2/public/get_index_price"

    def __init__(self, session: aiohttp.ClientSession | None = None) -> None:
        self.session = session
        self._owns_session = session is None

    async def __aenter__(self) -> "DeribitClient":
        if self.session is None:
            timeout = aiohttp.ClientTimeout(total=get_settings().deribit_http_timeout_seconds)
            self.session = aiohttp.ClientSession(timeout=timeout)
        return self

    async def __aexit__(self, *_: object) -> None:
        if self._owns_session and self.session is not None:
            await self.session.close()
            self.session = None

    async def fetch_index_price(self, ticker: str) -> float:
        settings = get_settings()

        try:
            response = await self.fetch_with_retry(
                f"{settings.deribit_url.rstrip('/')}{self.index_price_path}",
                params={"index_name": ticker},
            )

            value = response["result"]["index_price"]

            # bool тоже является int, поэтому исключаем его отдельно.
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                raise ValueError("Deribit returned a non-numeric index_price")

            price = float(value)

            if not math.isfinite(price) or price <= 0:
                raise ValueError("Deribit index_price must be finite and positive")

        except Exception as error:
            raise DeribitClientError("Failed to fetch index price from Deribit") from error

        logger.info("Received index price from Deribit: %s=%s", ticker, price)
        return price

    async def fetch_with_retry(
        self,
        url: str,
        *,
        method: str = "GET",
        params: Mapping[str, Any] | None = None,
        headers: Mapping[str, str] | None = None,
        json: Any = None,
        data: Any = None,
    ) -> Any:
        session = self.session
        if session is None or session.closed:
            raise RuntimeError("DeribitClient must be used as an async context manager")

        if json is not None and data is not None:
            raise ValueError("Provide either JSON or form data, not both")

        settings = get_settings()

        @retry(
            retry=retry_if_exception(is_retryable_error),
            stop=stop_after_attempt(settings.deribit_retry_attempts),
            wait=wait_random_exponential(
                multiplier=settings.deribit_retry_backoff_seconds,
                max=30,
            ),
            before_sleep=before_sleep_log(logger, logging.WARNING),
            reraise=True,
        )
        async def request() -> Any:
            async with session.request(
                method,
                url,
                params=params,
                headers=headers,
                json=json,
                data=data,
            ) as response:
                response.raise_for_status()
                return await response.json()

        return await request()
