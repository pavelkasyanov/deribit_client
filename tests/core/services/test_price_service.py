from unittest.mock import AsyncMock

import pytest

from app.core.errors import PriceNotFoundError
from app.core.models import Price
from app.core.repositories.price_repository import PriceRepository
from app.core.services.price_service import PriceService


@pytest.mark.asyncio
async def test_latest_price_is_returned():
    repository = AsyncMock(spec=PriceRepository)
    price = Price(ticker="btc_usd", price=60000)
    repository.get_latest.return_value = price

    assert await PriceService(repository).get_latest_price("btc_usd") is price
    repository.get_latest.assert_awaited_once_with("btc_usd")


@pytest.mark.asyncio
async def test_missing_latest_price_raises_domain_error():
    repository = AsyncMock(spec=PriceRepository)
    repository.get_latest.return_value = None

    with pytest.raises(PriceNotFoundError):
        await PriceService(repository).get_latest_price("btc_usd")
