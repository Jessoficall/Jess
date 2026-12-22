"""Public USD-M endpoints only. Times are UTC candle opens in milliseconds."""

import time
from io import BytesIO
from pathlib import Path

import httpx
import numpy as np
import pandas as pd

H = 3600000
BASE = "https://fapi.binance.com/fapi/v1/"
SYMBOL = "BTCUSDT"
FIELDS = [
    "open_time",
    "open",
    "high",
    "low",
    "close",
    "volume",
    "close_time",
    "quote_volume",
]


def validate(raw, funding, now):
    df = raw[FIELDS].astype(float)
    df = df[df.close_time < now].copy()
    if len(df) < 800 or not np.isfinite(df).all().all():
        raise ValueError("Insufficient or nonfinite history")
    if (
        (df.open_time % H != 0).any()
        or not df.open_time.diff().iloc[1:].eq(H).all()
        or not df.close_time.eq(df.open_time + H - 1).all()
    ):
        raise ValueError("Broken hourly sequence")
    if (
        (df.low > df[["open", "close"]].min(axis=1)).any()
        or (df.high < df[["open", "close"]].max(axis=1)).any()
        or (df[FIELDS[1:]] <= 0).any().any()
    ):
        raise ValueError("Invalid candle")
    df.index = df.open_time.astype("int64")
    # Binance records settlement a few milliseconds after the hour.
    funding = list(funding)
    f = pd.Series(
        [float(rate) for ts, rate in funding],
        index=[int(ts) // H * H for ts, rate in funding],
        dtype=float,
    )
    if f.index.has_duplicates or not np.isfinite(f).all() or (f.abs() > 0.1).any():
        raise ValueError("Invalid funding")
    due = df.index[df.index % (8 * H) == 0]
    if not due.isin(f.index).all() or (f.index % (8 * H) != 0).any():
        raise ValueError("Incomplete or unexpected BTC funding schedule")
    df["funding"] = f.reindex(df.index, fill_value=0)
    df["last_rate"] = f.reindex(df.index).ffill().fillna(0)
    return df


def archive(root=Path("data")):
    root.mkdir(exist_ok=True)

    def load(kind, month):
        key = "1h" if kind == "klines" else kind
        name = f"{SYMBOL}-{key}-2025-{month:02}.zip"
        path = root / name
        if not path.exists():
            folder = f"{SYMBOL}/1h" if kind == "klines" else SYMBOL
            url = f"https://data.binance.vision/data/futures/um/monthly/{kind}/{folder}/{name}"
            payload = httpx.get(url, timeout=30).raise_for_status().content
            pd.read_csv(BytesIO(payload), compression="zip")
            path.write_bytes(payload)
        return pd.read_csv(path)

    def quarter(kind):
        return pd.concat([load(kind, i) for i in (1, 2, 3)], ignore_index=True)

    rates = quarter("fundingRate")
    df = validate(
        quarter("klines"),
        zip(rates.calc_time, rates.last_funding_rate),
        time.time() * 1000,
    )
    if len(df) != 2160 or df.index[0] != 1735689600000:
        raise ValueError("Unexpected quarter")
    return df


def market(client):
    def get(endpoint, **params):
        return (
            client.get(BASE + endpoint, params=dict(symbol=SYMBOL, **params))
            .raise_for_status()
            .json()
        )

    rows = get("klines", interval="1h", limit=1000)
    now = int(time.time() * 1000)
    raw = pd.DataFrame([r[:8] for r in rows], columns=FIELDS)
    funding = get("fundingRate", limit=150)
    df = validate(raw, [(r["fundingTime"], r["fundingRate"]) for r in funding], now)
    if not H <= now - df.index[-1] < 2 * H:
        raise ValueError("Stale market")
    # The open bar is for chart display only. Never append it to model input.
    last = raw.iloc[-1].astype(float)
    if (
        last.open_time == df.index[-1] + H
        and np.isfinite(last).all()
        and last.close > 0
    ):
        df.attrs["forming"] = [int(last.open_time), *map(float, last.iloc[1:6])]
    return df


def snapshot(client):
    out = {}
    for key, endpoint in [("oi", "openInterest"), ("book", "depth")]:
        try:
            params = {"symbol": SYMBOL}
            if key == "book":
                params["limit"] = 20
            r = client.get(BASE + endpoint, params=params).raise_for_status().json()
            stamp = int(r["T" if key == "book" else "time"])
            if abs(time.time() * 1000 - stamp) > 120000:
                continue
            if key == "book":
                b, a = [sum(float(x[1]) for x in r[side]) for side in ("bids", "asks")]
                value = (b - a) / (b + a)
            else:
                value = float(r["openInterest"])
            if np.isfinite(value):
                out[key] = value
                out[key + "Time"] = stamp
        except (
            httpx.HTTPError,
            KeyError,
            ValueError,
            TypeError,
            ZeroDivisionError,
            IndexError,
        ):
            continue
    return out
