from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")

    app_name: str = "Crypto Paper Trading Bot"
    database_url: str = "sqlite:///./tradingbot.db"
    trading_mode: str = Field(default="paper", pattern="^paper$")
    exchange_id: str = "coinbase"
    symbol: str = "BTC/USD"
    starting_cash_usd: float = 1000.0
    max_position_usd: float = 100.0
    max_daily_loss_usd: float = 10.0
    max_trades_per_day: int = 12
    poll_seconds: int = 15
    fee_bps: float = 10.0
    slippage_bps: float = 5.0
    strategy_lookback: int = 20
    buy_deviation_bps: float = 20.0
    sell_deviation_bps: float = 15.0


@lru_cache
def get_settings() -> Settings:
    return Settings()
