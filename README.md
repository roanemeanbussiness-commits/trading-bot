# Crypto Paper Trading Bot

A small FastAPI-based crypto trading automation MVP. It runs in paper-trading mode by default, tracks simulated balances, positions, trades, PnL, and exposes a Solana-themed operator dashboard.

This is not financial advice and does not guarantee profit. Start paper-only, measure real fees/slippage assumptions, and only consider live trading after extended validation.

## Features

- Paper trading worker with strict risk limits
- Coinbase public ticker integration through `ccxt`
- SQLite persistence for local MVP
- Solana-themed dashboard for bot status, PnL, positions, trades, risk limits, strategy config, and live price history
- JSON API for status/control
- Dockerfile and Fly.io config skeleton

## Quick Start

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env
uvicorn app.main:app --reload
```

Open http://127.0.0.1:8000.

Useful API routes:

- `GET /api/status`
- `GET /api/dashboard`
- `POST /api/start`
- `POST /api/pause`
- `POST /api/tick`
- `POST /api/emergency-stop`

## Configuration

Edit `.env`:

```dotenv
TRADING_MODE=paper
EXCHANGE_ID=coinbase
SYMBOL=SOL/USD
STARTING_CASH_USD=1000
MAX_POSITION_USD=100
MAX_DAILY_LOSS_USD=10
MAX_TRADES_PER_DAY=12
POLL_SECONDS=15
```

## Fly.io

Create the app and deploy:

```powershell
fly launch
fly secrets set TRADING_MODE=paper EXCHANGE_ID=coinbase SYMBOL=SOL/USD
fly deploy
```

For production, use Postgres or a Fly Volume instead of the default local SQLite file. Keep one worker process running to avoid duplicate orders.

## Safety Notes

- Live trading is intentionally not implemented yet.
- API keys should never be committed. Use Fly secrets for deployment.
- The default strategy is a toy mean-reversion strategy for plumbing validation, not a proven edge.
