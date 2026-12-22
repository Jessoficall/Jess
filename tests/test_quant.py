import json

import httpx
import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient

from jess import api
from jess.data import FIELDS, H, market, validate
from jess.features import indicators
from jess.ledger import Costs, metrics, settle
from jess.paper import advance
from jess.research import decision, fold


@pytest.fixture
def data():
    rng = np.random.default_rng(8)
    t = np.arange(900) * H
    op = 100 * np.exp(np.cumsum(rng.normal(0, 0.004, len(t))))
    c = np.roll(op, -1)
    c[-1] = op[-1]
    v = rng.uniform(1, 8, len(t))
    raw = pd.DataFrame(
        dict(
            zip(
                FIELDS,
                [
                    t,
                    op,
                    np.maximum(op, c) + 1,
                    np.minimum(op, c) - 1,
                    c,
                    v,
                    t + H - 1,
                    v * c,
                ],
            )
        )
    )
    return validate(raw, [(i, 0.0001) for i in t[::8]], 900 * H)


@pytest.mark.parametrize(
    "bad", ["gap", "duplicate", "negative", "nan", "funding", "time"]
)
def test_reject(data, bad):
    raw = data.reset_index(drop=True)
    f = list(zip(data.index[::8], data.funding.iloc[::8]))
    if bad == "gap":
        raw = raw.drop(index=5)
    if bad == "duplicate":
        raw.loc[1, "open_time"] = 0
    if bad == "negative":
        raw.loc[7, "volume"] = -1
    if bad == "nan":
        raw.loc[80, "close"] = np.nan
    if bad == "funding":
        f.pop()
    if bad == "time":
        raw.loc[1, "close_time"] = 1
    with pytest.raises(ValueError):
        validate(raw, f, 900 * H)


def test_incomplete_candle_display_only(data, monkeypatch):
    monkeypatch.setattr("time.time", lambda: 899.5 * H / 1000)

    def mock(req):
        if req.url.path.endswith("klines"):
            return httpx.Response(200, json=data[FIELDS].values.tolist())
        return httpx.Response(
            200,
            json=[
                {"fundingTime": int(t), "fundingRate": 0.0001} for t in data.index[::8]
            ],
        )

    with httpx.Client(transport=httpx.MockTransport(mock)) as client:
        d = market(client)
    assert d.index[-1] == 898 * H and d.attrs["forming"][0] == 899 * H


def test_causal_features(data):
    before = indicators(data)
    data.iloc[-12:] *= 2
    pd.testing.assert_frame_equal(before.iloc[:-12], indicators(data).iloc[:-12])


def test_future_and_test_labels_do_not_change_forecast(data):
    x = indicators(data)
    labels = np.arange(len(x)) % 3
    first = fold(x, labels, 500, 510)[0]
    labels[499:] = 0
    x.iloc[501:] = 100
    other = fold(x, labels, 500, 510)[0]
    np.testing.assert_allclose(first["prob"], other["prob"], atol=1e-6)


def test_costs_and_both_funding_signs():
    assert settle(1, 0.01, 0.001) == pytest.approx(0.009 - 2.01 * 0.0008)
    assert settle(-1, 0.01, 0.001) == pytest.approx(-0.011 + 0.002 - 2.01 * 0.0008)
    assert settle(0, 0.2, 0.1) == 0
    assert settle(1, 0.1, 0, Costs(0, 0, 0)) == 0.1
    pnl = np.array([-0.1, 0.1])
    result = metrics(pnl, pnl)
    assert result["drawdown"] == pytest.approx(-0.1)
    assert result["net"] == pytest.approx(-0.01)
    assert result["win"] == 0.5


def test_abstain():
    p = np.array([0.2, 0.1, 0.7])
    assert decision(p, 1, True)[0] == 0
    assert decision(p, 0.5, False)[0] == 0
    assert decision(p, 1, False)[0] == 1


def test_paper_no_backfill_or_duplicate(data, tmp_path):
    db = tmp_path / "test.sqlite"
    sig = {"time": 897 * H, "position": 1}
    assert not advance(db, data.iloc[:-2], sig, 899 * H)["log"]
    advance(db, data.iloc[:-2], sig, 898 * H + 1)
    advance(db, data.iloc[:-2], dict(sig, position=-1), 898 * H + 2)
    for _ in range(2):
        result = advance(db, data, sig, 900 * H)
        assert result["trades"] == 1 and result["balance"] == pytest.approx(9984)


def test_end_to_end(data, monkeypatch, tmp_path):
    monkeypatch.setenv("JESS_DB", str(tmp_path / "api.sqlite"))
    monkeypatch.setattr(api, "market", lambda c: data)
    monkeypatch.setattr(api, "snapshot", lambda c: {})
    monkeypatch.setattr(api, "feed", api.Feed())
    monkeypatch.setattr("time.time", lambda: 900.2 * H / 1000)
    client = TestClient(api.app)
    assert client.get("/api/live").status_code == 503
    assert "JESS" in client.get("/").text
    api.feed.refresh(None)
    result = client.get("/api/live").json()["report"]
    assert len(result["history"]) == 288
    assert len(result["scores"]) == 7
    assert len(result["paper"]["log"]) == 1
    for f in result["folds"]:
        assert f["trainLast"] + 2 * H < f["validationFirst"]
        assert f["validationLast"] + 2 * H < f["testFirst"]
    for r in result["history"]:
        assert sum(r["prob"]) == pytest.approx(1)
        bar = data.loc[r["time"] + 2 * H]
        assert r["net"] == pytest.approx(
            settle(r["position"], bar.close / bar.open - 1, bar.funding)
        )
    json.dumps(result, allow_nan=False)
    monkeypatch.setattr("time.time", lambda: 901 * H / 1000)
    assert client.get("/api/live").status_code == 503
