from datetime import datetime, time

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.config import Settings
from app.models import BotState, PricePoint, Trade
from app.strategy import StrategyDecision


def get_or_create_state(db: Session, settings: Settings) -> BotState:
    state = db.get(BotState, 1)
    if state:
        return state

    state = BotState(id=1, status="paused", cash_usd=settings.starting_cash_usd)
    db.add(state)
    db.commit()
    db.refresh(state)
    return state


def today_trade_count(db: Session, symbol: str | None = None) -> int:
    start = datetime.combine(datetime.utcnow().date(), time.min)
    query = select(func.count()).select_from(Trade).where(Trade.created_at >= start)
    if symbol:
        query = query.where(Trade.symbol == symbol)
    return db.scalar(query) or 0


def today_realized_pnl(db: Session, symbol: str | None = None) -> float:
    start = datetime.combine(datetime.utcnow().date(), time.min)
    query = select(func.coalesce(func.sum(Trade.realized_pnl_usd), 0.0)).where(Trade.created_at >= start)
    if symbol:
        query = query.where(Trade.symbol == symbol)
    return db.scalar(query) or 0.0


def recent_prices(db: Session, symbol: str, limit: int) -> list[float]:
    rows = db.scalars(
        select(PricePoint.price)
        .where(PricePoint.symbol == symbol)
        .order_by(PricePoint.created_at.desc())
        .limit(limit)
    ).all()
    return list(reversed(rows))


def record_price(db: Session, symbol: str, price: float) -> None:
    db.add(PricePoint(symbol=symbol, price=price))


def execute_paper_trade(db: Session, settings: Settings, state: BotState, decision: StrategyDecision, price: float) -> None:
    if decision.signal == "buy":
        notional = min(settings.max_position_usd, state.cash_usd)
        if notional <= 0:
            return
        fill_price = price * (1 + settings.slippage_bps / 10_000)
        fee = notional * settings.fee_bps / 10_000
        amount = (notional - fee) / fill_price
        state.cash_usd -= notional
        total_cost = (state.avg_entry_price * state.base_amount) + notional
        state.base_amount += amount
        state.avg_entry_price = total_cost / state.base_amount
        db.add(Trade(symbol=settings.symbol, side="buy", price=fill_price, amount=amount, notional_usd=notional, fee_usd=fee, reason=decision.reason))

    if decision.signal == "sell" and state.base_amount > 0:
        fill_price = price * (1 - settings.slippage_bps / 10_000)
        gross = state.base_amount * fill_price
        fee = gross * settings.fee_bps / 10_000
        cost_basis = state.avg_entry_price * state.base_amount
        realized = gross - fee - cost_basis
        amount = state.base_amount
        state.cash_usd += gross - fee
        state.base_amount = 0
        state.avg_entry_price = 0
        state.realized_pnl_usd += realized
        db.add(Trade(symbol=settings.symbol, side="sell", price=fill_price, amount=amount, notional_usd=gross, fee_usd=fee, realized_pnl_usd=realized, reason=decision.reason))


def apply_tick(db: Session, settings: Settings, price: float, decision: StrategyDecision) -> BotState:
    state = get_or_create_state(db, settings)
    state.last_price = price
    state.last_signal = decision.signal
    state.updated_at = datetime.utcnow()

    if state.status != "running":
        return state
    if today_realized_pnl(db, settings.symbol) <= -settings.max_daily_loss_usd:
        state.status = "paused"
        state.last_signal = "risk_pause"
        return state
    if today_trade_count(db, settings.symbol) >= settings.max_trades_per_day:
        state.last_signal = "trade_limit"
        return state

    execute_paper_trade(db, settings, state, decision, price)
    return state
