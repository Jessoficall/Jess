import json
from functools import wraps
from threading import Lock

import numpy as np

from .data import H, archive
from .features import indicators
from .ledger import Costs, benchmarks, metrics, settle
from .models import NAMES, predict

VAL = 96
GAP = 2
BAND = 0.0015


def decision(p, agreement, anomaly):
    if anomaly:
        return 0, "Anomaly"
    if p.argmax() == 1:
        return 0, "Range"
    if p.max() < 0.46:
        return 0, "Low confidence"
    if agreement < 2 / 3:
        return 0, "Disagreement"
    return int(p.argmax()) - 1, "Consensus"


def fold(x, y, start, end):
    stop = start - GAP - VAL - GAP
    if stop < 240:
        raise ValueError("Training window too short")
    probs, states = predict(x.iloc[:end], y, stop)
    # Two purged rows on both sides of validation.
    val = slice(GAP, GAP + VAL)
    truth = np.eye(3)[y[stop + GAP : start - GAP]]
    errors = ((probs[val] - truth[:, None, :]) ** 2).sum(axis=2)
    result = []
    for i in range(start, end):
        state = states[i - stop]
        mask = states[val] == state
        loss = (errors[mask].sum(axis=0) + 24 * errors.mean(axis=0)) / (mask.sum() + 24)
        weights = np.exp(-6 * loss)
        weights /= weights.sum()
        votes = probs[i - stop]
        p = weights @ votes
        agreement = float((votes.argmax(1) == p.argmax()).mean())
        row = x.iloc[i]
        anomaly = bool(abs(row.volumeZ) > 4 or abs(row.shock) > 4)
        position, reason = decision(p, agreement, anomaly)
        result.append(
            {
                "time": int(x.index[i]),
                "regime": str(state),
                "prob": p.tolist(),
                "confidence": float(p.max()),
                "entropy": float(-(p * np.log(p.clip(1e-12))).sum() / np.log(3)),
                "agreement": agreement,
                "anomaly": anomaly,
                "position": position,
                "reason": reason,
                "weights": weights.tolist(),
                "votes": votes.tolist(),
            }
        )
    return result


_training = Lock()


def synchronized(fn):
    @wraps(fn)
    def wrapped(*args, **kwargs):
        with _training:
            return fn(*args, **kwargs)

    return wrapped


@synchronized
def run(d, blocks=3, size=96, costs=None):
    costs = costs or Costs()
    x = indicators(d)
    change = (d.close / d.open - 1).reindex(x.index).shift(-GAP)
    y = np.digitize(change.values, [-BAND, BAND])
    end = len(x) - GAP
    start = end - blocks * size
    rows = []
    splits = []
    for i in range(start, end, size):
        rows.extend(fold(x, y, i, i + size))
        splits.append(
            {
                "trainLast": int(x.index[i - VAL - 2 * GAP - 1]),
                "validationFirst": int(x.index[i - VAL - GAP]),
                "validationLast": int(x.index[i - GAP - 1]),
                "testFirst": int(x.index[i]),
                "testLast": int(x.index[i + size - 1]),
            }
        )
    latest = fold(x, y, len(x) - 1, len(x))[0]
    future = d.loc[[r["time"] + GAP * H for r in rows]]
    returns = change.values[start:end]
    target = y[start:end]
    positions = np.array([r["position"] for r in rows])
    net = settle(positions, returns, future.funding.values, costs)
    scores = {}
    votes = np.array([r["votes"] for r in rows])
    ensemble = np.array([r["prob"] for r in rows])
    for name, p in zip(NAMES + ["JESS"], [*votes.transpose(1, 0, 2), ensemble]):
        scores[name] = {
            "accuracy": float((p.argmax(1) == target).mean()),
            "brier": float(((p - np.eye(3)[target]) ** 2).sum(1).mean()),
            "peerAgreement": float((votes.argmax(2) == p.argmax(1)[:, None]).mean())
            if name == "JESS"
            else float((votes.argmax(2) == p.argmax(1)[:, None]).sum(1).mean() - 1)
            / (len(NAMES) - 1),
        }
    failures = {}
    for i, r in enumerate(rows):
        r.pop("votes")
        r.pop("weights")
        r.update(actual=int(target[i]) - 1, net=float(net[i]))
        if np.argmax(r["prob"]) != target[i]:
            key = (
                r["regime"]
                + " / "
                + (
                    "shock"
                    if r["anomaly"]
                    else "split"
                    if r["agreement"] < 2 / 3
                    else "consensus"
                )
            )
            failures[key] = failures.get(key, 0) + 1
        if net[i] < 0:
            r["loss"] = (
                "Costs / funding"
                if positions[i] * returns[i] >= 0
                else "Wrong direction"
            )
    return {
        "scores": scores,
        "strategies": {
            "JESS": metrics(net, net[positions != 0]),
            **benchmarks(future, costs),
        },
        "equity": np.cumprod(1 + net).tolist(),
        "failures": failures,
        "history": rows,
        "latest": latest,
        "features": x.iloc[-1].to_dict(),
        "folds": splits,
        "costs": vars(costs),
        "names": NAMES,
    }


if __name__ == "__main__":
    print(json.dumps(run(archive(), 4, 240), allow_nan=False))
