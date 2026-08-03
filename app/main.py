from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db import get_db, init_db
from app.models import BotState, Trade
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
            "today_pnl": today_realized_pnl(db),
            "today_trades": today_trade_count(db),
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
        "today_pnl_usd": today_realized_pnl(db),
        "today_trades": today_trade_count(db),
        "last_signal": state.last_signal,
        "updated_at": state.updated_at,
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
