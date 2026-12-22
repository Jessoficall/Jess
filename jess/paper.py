"""A forward-only simulator. No wallet, keys, exchange writes or leverage."""

import sqlite3
from contextlib import closing

from .data import H
from .ledger import settle


def advance(path, d, signal, now):
    with closing(sqlite3.connect(path)) as db, db:
        db.execute(
            "CREATE TABLE IF NOT EXISTS paper(entry INTEGER PRIMARY KEY, position INTEGER, queued INTEGER, net REAL)"
        )
        for entry, pos in db.execute(
            "SELECT entry,position FROM paper WHERE net IS NULL ORDER BY entry"
        ).fetchall():
            if entry < d.index[0]:
                raise ValueError("Unresolved paper trade outside market history")
            if entry in d.index:
                bar = d.loc[entry]
                net = settle(pos, bar.close / bar.open - 1, bar.funding)
                db.execute("UPDATE paper SET net=? WHERE entry=?", (net, entry))
        entry = signal["time"] + 2 * H
        if entry - H <= now < entry and signal["time"] == d.index[-1]:
            db.execute(
                "INSERT OR IGNORE INTO paper VALUES(?,?,?,NULL)",
                (entry, signal["position"], now),
            )
        balance = 10000.0
        count = 0
        for pos, net in db.execute(
            "SELECT position,net FROM paper WHERE net IS NOT NULL ORDER BY entry"
        ):
            balance *= 1 + net
            count += int(pos != 0)
        log = [
            {"entry": t, "position": p, "net": n}
            for t, p, n in db.execute(
                "SELECT entry,position,net FROM paper ORDER BY entry DESC LIMIT 24"
            )
        ]
        return {"balance": balance, "trades": count, "log": log}
