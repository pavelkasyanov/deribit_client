import asyncio
from datetime import UTC, datetime

import pytest
from sqlalchemy.exc import IntegrityError

from app.core.models import Price
from app.core.repositories.price_repository import PriceRepository


def test_repository_persists_and_queries_prices(db_sessions):
    async def exercise():
        time_100 = datetime.fromtimestamp(100, UTC)
        time_150 = datetime.fromtimestamp(150, UTC)
        time_200 = datetime.fromtimestamp(200, UTC)
        async with db_sessions() as session:
            repository = PriceRepository(session)
            await repository.add_many(
                [
                    Price(ticker="btc_usd", price=100.0, timestamp=time_100),
                    Price(ticker="btc_usd", price=110.0, timestamp=time_200),
                    Price(ticker="eth_usd", price=10.0, timestamp=time_150),
                    Price(ticker="ada_usd", price=20.0),
                ]
            )

            all_btc = await repository.list_by_ticker("btc_usd", limit=100)
            latest_btc = await repository.get_latest("btc_usd")
            latest_ada = await repository.get_latest("ada_usd")
            range_btc = await repository.list_history("btc_usd", time_100, time_100, limit=100)
            missing_sol = await repository.get_latest("sol_usd")

            assert {price.timestamp for price in all_btc} == {time_100, time_200}
            assert latest_btc is not None and latest_btc.price == 110.0
            assert latest_ada is not None and latest_ada.timestamp.tzinfo is not None
            assert [price.timestamp for price in range_btc] == [time_100]
            assert missing_sol is None

    asyncio.run(exercise())


@pytest.mark.parametrize("value", [0, -1, float("nan"), float("inf"), float("-inf")])
def test_database_rejects_invalid_prices(db_sessions, value):
    async def exercise():
        async with db_sessions() as session:
            with pytest.raises(IntegrityError, match="ck_prices_price_finite_positive"):
                await PriceRepository(session).add_many([Price(ticker="btc_usd", price=value)])
            await session.rollback()

    asyncio.run(exercise())


@pytest.mark.parametrize("method", ["list_by_ticker", "list_history"])
def test_repository_paginates_in_stable_timestamp_and_id_order(db_sessions, method):
    async def exercise():
        async with db_sessions() as session:
            repository = PriceRepository(session)
            prices = [
                Price(ticker="btc_usd", price=300, timestamp=datetime.fromtimestamp(300, UTC)),
                Price(ticker="btc_usd", price=100, timestamp=datetime.fromtimestamp(100, UTC)),
                Price(ticker="eth_usd", price=999, timestamp=datetime.fromtimestamp(100, UTC)),
                Price(ticker="btc_usd", price=101, timestamp=datetime.fromtimestamp(100, UTC)),
                Price(ticker="btc_usd", price=200, timestamp=datetime.fromtimestamp(200, UTC)),
            ]
            await repository.add_many(prices)
            read = getattr(repository, method)

            first = await read("btc_usd", limit=2)
            second = await read("btc_usd", limit=2, offset=2)
            beyond_end = await read("btc_usd", limit=2, offset=4)

            assert [price.price for price in first] == [100, 101]
            assert [price.price for price in second] == [200, 300]
            assert {price.id for price in first}.isdisjoint(price.id for price in second)
            assert beyond_end == []

    asyncio.run(exercise())


@pytest.mark.parametrize(
    "from_time, to_time",
    [(200, None), (None, 400), (200, 400)],
)
def test_repository_filters_history_before_pagination(db_sessions, from_time, to_time):
    async def exercise():
        async with db_sessions() as session:
            repository = PriceRepository(session)
            await repository.add_many(
                [
                    Price(
                        ticker="btc_usd",
                        price=timestamp,
                        timestamp=datetime.fromtimestamp(timestamp, UTC),
                    )
                    for timestamp in [500, 300, 100, 400, 200]
                ]
            )

            page = await repository.list_history(
                "btc_usd",
                datetime.fromtimestamp(from_time, UTC) if from_time is not None else None,
                datetime.fromtimestamp(to_time, UTC) if to_time is not None else None,
                limit=1,
                offset=1,
            )

            assert [price.price for price in page] == [200 if from_time is None else 300]

    asyncio.run(exercise())
