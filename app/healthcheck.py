import asyncio
import logging

import aiohttp

from app.core.config import get_settings


async def check() -> None:
    settings = get_settings()
    timeout = aiohttp.ClientTimeout(total=settings.healthcheck_timeout_seconds)
    async with aiohttp.ClientSession(timeout=timeout) as session:
        async with session.get(settings.healthcheck_url) as response:
            response.raise_for_status()


def main() -> None:
    try:
        asyncio.run(check())
    except (aiohttp.ClientError, TimeoutError) as error:
        logging.getLogger(__name__).error("Application readiness check failed: %s", error)
        raise SystemExit(1) from None


if __name__ == "__main__":
    main()
