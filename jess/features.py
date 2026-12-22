import numpy as np
import pandas as pd


def indicators(d):
    c, h, l, v = d.close, d.high, d.low, d.volume
    x = pd.DataFrame(index=d.index)

    def ema(n):
        return c.ewm(span=n, adjust=False).mean()

    def smooth(s):
        return s.ewm(alpha=1 / 14, adjust=False).mean()

    x["return"] = c.pct_change()
    x["vol"] = x["return"].rolling(24).std()
    up, down = smooth(c.diff().clip(lower=0)), smooth(-c.diff().clip(upper=0))
    x["rsi"] = (100 * up / (up + down)).fillna(50)
    macd = ema(12) - ema(26)
    x["macd"] = macd / c
    x["signal"] = macd.ewm(span=9, adjust=False).mean() / c
    tr = pd.concat([h - l, (h - c.shift()).abs(), (l - c.shift()).abs()], axis=1).max(
        axis=1
    )
    x["atr"] = smooth(tr) / c
    for n in (20, 50, 100, 200):
        x[f"ema{n}"] = ema(n) / c - 1
    mid = c.rolling(20).mean()
    width = c.rolling(20).std(ddof=0) * 2
    x["upper"] = (mid + width) / c - 1
    x["lower"] = (mid - width) / c - 1
    top, bottom = h.rolling(72).max(), l.rolling(72).min()
    for ratio in (0.382, 0.5, 0.618):
        x[f"fib{ratio}"] = (top - (top - bottom) * ratio) / c - 1
    x["vwap"] = d.quote_volume.rolling(24).sum() / v.rolling(24).sum() / c - 1
    prior = v.shift().rolling(48)
    x["volumeZ"] = (v - prior.mean()) / prior.std().clip(lower=1e-8)
    x["shock"] = x["return"] / x.vol.shift().clip(lower=1e-8)
    x["rate"] = d.last_rate
    x["trend"] = (ema(20) - ema(100)) / c
    x = x.iloc[199:]
    if not np.isfinite(x).all().all():
        raise ValueError("Invalid features")
    return x
