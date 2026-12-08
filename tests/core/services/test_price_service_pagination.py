from datetime import UTC, datetime
from unittest.mock import AsyncMock

import pytest

from app.core.models import Price
from app.core.repositories.price_repository import PriceRepository
from app.core.services.price_service import PriceService


@pytest.mark.asyncio
async def test_list_prices_passes_pagination_to_repository():
    repository = AsyncMock(spec=PriceRepository)
    expected = [Price(ticker="btc_usd", price=100)]
    repository.list_by_ticker.return_value = expected

    result = await PriceService(repository).list_prices("btc_usd", limit=10, offset=20)

    assert result is expected
    repository.list_by_ticker.assert_awaited_once_with("btc_usd", limit=10, offset=20)


@pytest.mark.asyncio
async def test_get_history_passes_filters_and_pagination_to_repository():
    repository = AsyncMock(spec=PriceRepository)
    expected = [Price(ticker="btc_usd", price=100)]
    repository.list_history.return_value = expected
    start = datetime.fromtimestamp(100, UTC)
    end = datetime.fromtimestamp(200, UTC)

    result = await PriceService(repository).get_history("btc_usd", start, end, limit=10, offset=20)

    assert result is expected
    repository.list_history.assert_awaited_once_with("btc_usd", start, end, limit=10, offset=20)
