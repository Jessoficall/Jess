# JESS Quant AI

[Turkish guide and tables](../README.md) · [Prototype audit](review.md) · [Experiment](results.json)

Hourly Binance USD-M BTCUSDT perpetual futures research. No real orders,
account integration or API keys. There is no guarantee of profit.

## Setup

Use x86-64 Linux, Python 3.12, libgomp1 and an internet connection.
Run from the repository root.

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install --extra-index-url https://download.pytorch.org/whl/cpu -r requirements.txt
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
python -m uvicorn jess.api:app --host 127.0.0.1 --port 8000
```

Alternatively, use Docker BuildKit.

```bash
docker build -t jess-quant .
docker run --rm -p 127.0.0.1:8000:8000 -v jess-state:/state jess-quant
```

Open http://127.0.0.1:8000 and /docs. Keep this single-worker server local.
There is no authentication. Public Binance endpoints are polled roughly every
30 seconds. The Turkish dashboard can show the forming candle. Select 1G, 3G
or 7G for one, three or seven days. Yükseliş, Yatay and Düşüş mean up, flat
and down. Bekle means abstain. Arşiv selects historical replay.
GET /api/live returns 503 without current candles. A null report means
analysis is unavailable or training. GET /api/archive runs the fixed study.
Regional restrictions may apply. There is no synthetic fallback.

One SQLite account starts with 10,000 simulated USDT independently of the
browser view. Only the first decision per target hour is queued. Missed signals
are skipped. The account books closed returns. An unresolved trade older than
the live window stops settlement. Back up the database. Export JESS_DB to
select a different path before starting another experiment. The default is
paper.sqlite. No dotenv loader is used. Keep secrets out of Git.

## Reproduction

```bash
python -m jess.research > data-report.json
sha256sum -c docs/archive.sha256
python -m pip install pytest==9.2.0 ruff==0.17.8
python -m pytest -q
ruff check jess tests
ruff format --check jess tests
```

Tests use synthetic inputs. The research command uses six public Binance Vision
ZIPs cached in data/. Seed 42. Hardware and numerical library versions may
affect results. Timestamps are UTC bar opens in milliseconds. Archive training
starts in January 2025. Evaluation covers 20 February through 31 March inclusive,
960 targets across four expanding-window folds. The live test uses three
96-hour blocks. Live decisions retrain hourly so paper and replay can differ.

## Methods and limits

- data.py validates continuity, OHLCV and eight-hour funding. features.py drops
  199 warmup rows. Inputs include RSI, ATR, MACD, EMAs, Bollinger bands, 72-hour
  Fibonacci levels, 24-hour VWAP, volatility, funding and volume and price shocks.
  Open interest and top-20 book imbalance are live context only.
- models.py uses PyTorch for 12-bar recurrent and attention networks trained for
  six epochs. XGBoost uses the last feature row. Baselines are smoothed training
  frequencies and last direction blended with those frequencies. Scaling and
  KMeans on trend and volatility fit only on training data.
- research.py forecasts bar t+2 open-to-close after t closes, leaving one hour
  to act. Flat spans [−0.15%, +0.15%). Purge two rows either side of 96 validation
  hours. Blend regime Brier losses with 24 observations worth of overall
  validation loss. Normalize exp(−6 × loss). Confidence is maximum probability,
  uncertainty is normalized entropy. Peer agreement measures matching class
  votes. Probabilities are uncalibrated. Skip flat forecasts, confidence below
  46%, fewer than four agreeing votes or absolute volume or price surprises
  above four standard deviations. Error groups do not establish causality.
- ledger.py and paper.py use 1× exposure. Each side costs 5 bps commission,
  1 bp half-spread and 2 bps slippage. Signed funding is applied at target
  open. Buy and hold uses fixed BTC quantity. Annualized Sharpe uses hourly
  returns, zero risk-free rate and √8760. Drawdown uses closing equity. Funding
  timing, mark prices, liquidation, market impact and fills are simplified.
- api.py serves native ES modules and Canvas in the FastAPI process to avoid
  a second server and external chart dependencies.

The ensemble lost **15.02%** versus 15.00% lost by holding and 0% for cash.
Of 97 trades, 56 lost on direction and six more after costs and funding.
XGBoost had the best directional accuracy (40.10%). The ensemble had the lowest
Brier score (0.6520). This short study provides no evidence of a profitable edge.
Reserve unseen periods for further evaluation.
