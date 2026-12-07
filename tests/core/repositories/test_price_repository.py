import asyncio

from app.core.models import Price
from app.core.repositories.price_repository import PriceRepository


def test_repository_persists_and_queries_prices(db_sessions):
    async def exercise():
        async with db_sessions() as session:
            repository = PriceRepository(session)
            await repository.add_many(
                [
                    Price(ticker="btc_usd", price=100.0, timestamp=100),
                    Price(ticker="btc_usd", price=110.0, timestamp=200),
                    Price(ticker="eth_usd", price=10.0, timestamp=150),
                ]
            )

            all_btc = await repository.list_by_ticker("btc_usd")
            latest_btc = await repository.get_latest("btc_usd")
            range_btc = await repository.list_history("btc_usd", 100, 100)
            missing_sol = await repository.get_latest("sol_usd")

            assert [price.timestamp for price in all_btc] == [100, 200]
            assert latest_btc is not None and latest_btc.price == 110.0
            assert [price.timestamp for price in range_btc] == [100]
            assert missing_sol is None

    asyncio.run(exercise())
