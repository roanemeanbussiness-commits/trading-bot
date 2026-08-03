import asyncio

import ccxt


class MarketDataClient:
    def __init__(self, exchange_id: str) -> None:
        exchange_cls = getattr(ccxt, exchange_id)
        self.exchange = exchange_cls({"enableRateLimit": True})

    async def fetch_last_price(self, symbol: str) -> float:
        return await asyncio.to_thread(self._fetch_last_price, symbol)

    def _fetch_last_price(self, symbol: str) -> float:
        ticker = self.exchange.fetch_ticker(symbol)
        price = ticker.get("last") or ticker.get("close") or ticker.get("bid") or ticker.get("ask")
        if not price:
            raise RuntimeError(f"No usable ticker price returned for {symbol}")
        return float(price)
