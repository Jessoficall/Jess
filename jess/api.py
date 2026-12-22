import asyncio
import logging
import os
import time
from contextlib import asynccontextmanager
from pathlib import Path

import httpx
from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles

from .data import H, archive, market, snapshot
from .paper import advance
from .research import run

log = logging.getLogger(__name__)


def bars(d):
    return [
        [int(t), *map(float, row)]
        for t, row in zip(d.index, d[["open", "high", "low", "close", "volume"]].values)
    ]


class Feed:
    def __init__(self):
        self.report = None
        self.chart = None
        self.error = None

    def refresh(self, client):
        d = market(client)
        stamp = int(d.index[-1])
        self.chart = dict(
            time=stamp,
            candles=bars(d.tail(240)),
            forming=d.attrs.get("forming"),
            sampled=int(time.time() * 1000),
            **snapshot(client),
        )
        if self.report is None or self.report["latest"]["time"] != stamp:
            result = run(d)
            now = int(time.time() * 1000)
            if now >= stamp + 2 * H:
                raise ValueError("Expired forecast")
            result["paper"] = advance(
                os.getenv("JESS_DB", "paper.sqlite"), d, result["latest"], now
            )
            self.report = result
        self.error = None

    def read(self):
        chart, report = self.chart, self.report
        now = int(time.time() * 1000)
        if chart is None or now >= chart["time"] + 2 * H:
            raise HTTPException(503, self.error or "Waiting for fresh Binance candles")
        current = (
            report if report and report["latest"]["time"] == chart["time"] else None
        )
        return {"market": chart, "report": current, "error": self.error}

    async def loop(self):
        with httpx.Client(timeout=12) as client:
            while True:
                try:
                    await asyncio.to_thread(self.refresh, client)
                except Exception as exc:
                    self.error = type(exc).__name__
                    log.exception("Market refresh failed")
                await asyncio.sleep(30)


feed = Feed()
historical = None
lock = asyncio.Lock()


@asynccontextmanager
async def lifespan(app):
    task = asyncio.create_task(feed.loop())
    try:
        yield
    finally:
        task.cancel()
        await asyncio.gather(task, return_exceptions=True)


app = FastAPI(title="JESS Quant AI", lifespan=lifespan)


@app.get("/api/live")
def live():
    return feed.read()


@app.get("/api/archive")
async def historical_report():
    global historical
    async with lock:
        if historical is None:

            def build():
                d = archive()
                return {
                    "market": {"time": int(d.index[-1]), "candles": bars(d.tail(240))},
                    "report": run(d, 4, 240),
                }

            try:
                historical = await asyncio.to_thread(build)
            except Exception as exc:
                log.exception("Archive unavailable")
                raise HTTPException(503, "Archive unavailable") from exc
        return historical


app.mount(
    "/", StaticFiles(directory=Path(__file__).parent / "web", html=True), name="web"
)
