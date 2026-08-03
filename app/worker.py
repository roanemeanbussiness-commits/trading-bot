import asyncio
import logging

from app.config import Settings
from app.db import SessionLocal
from app.exchange import MarketDataClient
from app.strategy import MeanReversionStrategy
from app.trader import apply_tick, get_or_create_state, recent_prices, record_price

logger = logging.getLogger(__name__)


class TradingWorker:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.market_data = MarketDataClient(settings.exchange_id)
        self.strategy = MeanReversionStrategy(settings.buy_deviation_bps, settings.sell_deviation_bps)
        self._task: asyncio.Task | None = None
        self._stop = asyncio.Event()

    def start(self) -> None:
        if self._task and not self._task.done():
            return
        self._stop.clear()
        self._task = asyncio.create_task(self._run())

    async def stop(self) -> None:
        self._stop.set()
        if self._task:
            await self._task

    async def _run(self) -> None:
        while not self._stop.is_set():
            try:
                await self.tick()
            except Exception:
                logger.exception("Trading tick failed")
            await asyncio.sleep(self.settings.poll_seconds)

    async def tick(self) -> None:
        price = await self.market_data.fetch_last_price(self.settings.symbol)
        with SessionLocal() as db:
            state = get_or_create_state(db, self.settings)
            record_price(db, self.settings.symbol, price)
            prices = recent_prices(db, self.settings.symbol, self.settings.strategy_lookback - 1)
            prices.append(price)
            apply_tick(
                db,
                self.settings,
                price,
                self.strategy.decide(prices, has_position=state.base_amount > 0),
            )
            db.commit()
