from datetime import datetime

from fastapi import Query

from app.core.config import get_settings
from app.core.errors import InvalidTickerError, InvalidTimeRangeError


async def validate_ticker(ticker: str = Query(...)) -> str:
    normalized = ticker.lower()
    if normalized not in get_settings().supported_tickers:
        raise InvalidTickerError("ticker not supported")
    return normalized


def validate_time_range(from_time: datetime | None, to_time: datetime | None) -> None:
    if from_time is not None and to_time is not None and from_time > to_time:
        raise InvalidTimeRangeError("from_time must be less than or equal to to_time")
