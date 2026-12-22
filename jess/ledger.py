from dataclasses import dataclass

import numpy as np


@dataclass(frozen=True)
class Costs:
    fee: float = 0.0005
    spread: float = 0.0002
    slippage: float = 0.0002

    @property
    def side(self):
        return self.fee + self.spread / 2 + self.slippage


def settle(position, change, rate, costs=Costs()):
    return position * (change - rate) - abs(position) * (2 + change) * costs.side


def metrics(net, trades):
    equity = np.r_[1.0, np.cumprod(1 + net)]
    vol = net.std(ddof=1)
    return {
        "net": float(equity[-1] - 1),
        "drawdown": float((equity / np.maximum.accumulate(equity) - 1).min()),
        "sharpe": float(net.mean() / vol * np.sqrt(8760)) if vol > 1e-12 else None,
        "trades": len(trades),
        "win": float((trades > 0).mean()) if len(trades) else None,
    }


def benchmarks(d, costs):
    change = (d.close / d.open - 1).values
    rate = d.funding.values
    active = settle(np.ones(len(d)), change, rate, costs)
    # One constant BTC quantity. Deduct funding on hourly open notional.
    price = d.close.values / d.open.iloc[0]
    nav = price - costs.side - np.cumsum(rate * d.open.values / d.open.iloc[0])
    nav[-1] -= price[-1] * costs.side
    net = nav / np.r_[1.0, nav[:-1]] - 1
    return {
        "Always long 1h": metrics(active, active),
        "Buy & hold": metrics(net, nav[-1:] - 1),
        "Cash": metrics(np.zeros(len(d)), np.array([])),
    }
