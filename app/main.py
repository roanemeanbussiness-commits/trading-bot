from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db import get_db, init_db
from app.models import BotState, PricePoint, Trade
from app.trader import get_or_create_state, today_realized_pnl, today_trade_count
from app.worker import TradingWorker

settings = get_settings()
templates = Jinja2Templates(directory="app/templates")
worker = TradingWorker(settings)


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    worker.start()
    yield
    await worker.stop()


app = FastAPI(title=settings.app_name, lifespan=lifespan)


@app.get("/", response_class=HTMLResponse)
def dashboard(request: Request, db: Session = Depends(get_db)):
    state = get_or_create_state(db, settings)
    trades = db.scalars(select(Trade).order_by(Trade.created_at.desc()).limit(25)).all()
    equity = state.cash_usd + (state.base_amount * (state.last_price or 0))
    return templates.TemplateResponse(
        "dashboard.html",
        {
            "request": request,
            "settings": settings,
            "state": state,
            "trades": trades,
            "equity": equity,
            "today_pnl": today_realized_pnl(db, settings.symbol),
            "today_trades": today_trade_count(db, settings.symbol),
        },
    )


@app.get("/api/status")
def status(db: Session = Depends(get_db)):
    state = get_or_create_state(db, settings)
    equity = state.cash_usd + (state.base_amount * (state.last_price or 0))
    return {
        "status": state.status,
        "symbol": settings.symbol,
        "last_price": state.last_price,
        "cash_usd": state.cash_usd,
        "base_amount": state.base_amount,
        "equity_usd": equity,
        "today_pnl_usd": today_realized_pnl(db, settings.symbol),
        "today_trades": today_trade_count(db, settings.symbol),
        "last_signal": state.last_signal,
        "updated_at": state.updated_at,
    }


@app.get("/api/dashboard")
def dashboard_data(db: Session = Depends(get_db)):
    state = get_or_create_state(db, settings)
    trades = db.scalars(
        select(Trade)
        .where(Trade.symbol == settings.symbol)
        .order_by(Trade.created_at.desc())
        .limit(50)
    ).all()
    prices = db.scalars(
        select(PricePoint)
        .where(PricePoint.symbol == settings.symbol)
        .order_by(PricePoint.created_at.desc())
        .limit(80)
    ).all()
    equity = state.cash_usd + (state.base_amount * (state.last_price or 0))
    start_equity = settings.starting_cash_usd
    daily_pnl = today_realized_pnl(db, settings.symbol)
    position_value = state.base_amount * (state.last_price or 0)

    return {
        "settings": {
            "exchange_id": settings.exchange_id,
            "symbol": settings.symbol,
            "max_position_usd": settings.max_position_usd,
            "max_daily_loss_usd": settings.max_daily_loss_usd,
            "max_trades_per_day": settings.max_trades_per_day,
            "poll_seconds": settings.poll_seconds,
            "fee_bps": settings.fee_bps,
            "slippage_bps": settings.slippage_bps,
            "strategy_lookback": settings.strategy_lookback,
            "buy_deviation_bps": settings.buy_deviation_bps,
            "sell_deviation_bps": settings.sell_deviation_bps,
        },
        "state": {
            "status": state.status,
            "last_price": state.last_price,
            "cash_usd": state.cash_usd,
            "base_amount": state.base_amount,
            "avg_entry_price": state.avg_entry_price,
            "position_value_usd": position_value,
            "equity_usd": equity,
            "return_pct": ((equity - start_equity) / start_equity) * 100 if start_equity else 0,
            "today_pnl_usd": daily_pnl,
            "today_trades": today_trade_count(db, settings.symbol),
            "last_signal": state.last_signal,
            "updated_at": state.updated_at.isoformat(),
        },
        "prices": [
            {"time": point.created_at.isoformat(), "price": point.price}
            for point in reversed(prices)
        ],
        "trades": [
            {
                "time": trade.created_at.isoformat(),
                "symbol": trade.symbol,
                "side": trade.side,
                "price": trade.price,
                "amount": trade.amount,
                "notional_usd": trade.notional_usd,
                "fee_usd": trade.fee_usd,
                "realized_pnl_usd": trade.realized_pnl_usd,
                "reason": trade.reason,
            }
            for trade in trades
        ],
    }


@app.post("/api/tick")
async def tick():
    await worker.tick()
    return {"ok": True}


@app.post("/api/start")
def start_bot(db: Session = Depends(get_db)):
    state = get_or_create_state(db, settings)
    state.status = "running"
    db.commit()
    return {"status": state.status}


@app.post("/api/pause")
def pause_bot(db: Session = Depends(get_db)):
    state = get_or_create_state(db, settings)
    state.status = "paused"
    db.commit()
    return {"status": state.status}


@app.post("/api/emergency-stop")
def emergency_stop(db: Session = Depends(get_db)):
    state = get_or_create_state(db, settings)
    state.status = "stopped"
    db.commit()
    return {"status": state.status}
