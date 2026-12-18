"""SQLite persistence for alerts and price history."""
from __future__ import annotations

import sqlite3
from datetime import datetime, timezone
from typing import List, Optional

from .models import CONDITIONS, Alert, PricePoint

SCHEMA = """
CREATE TABLE IF NOT EXISTS alerts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    asset TEXT NOT NULL,
    condition TEXT NOT NULL CHECK (condition IN ('above','below')),
    threshold REAL NOT NULL,
    currency TEXT NOT NULL DEFAULT 'usd',
    active INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL,
    triggered_at TEXT
);
CREATE TABLE IF NOT EXISTS prices (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    asset TEXT NOT NULL,
    currency TEXT NOT NULL,
    price REAL NOT NULL,
    ts TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_prices_asset_ts ON prices(asset, ts);
"""


def utcnow() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")


class Storage:
    def __init__(self, path: str = "pricewatch.db"):
        self.conn = sqlite3.connect(path)
        self.conn.row_factory = sqlite3.Row
        self.conn.executescript(SCHEMA)

    def close(self) -> None:
        self.conn.close()

    # -- alerts ------------------------------------------------------------
    def add_alert(self, asset: str, condition: str, threshold: float, currency: str = "usd") -> Alert:
        if condition not in CONDITIONS:
            raise ValueError(f"condition must be one of {CONDITIONS}")
        if threshold <= 0:
            raise ValueError("threshold must be positive")
        cur = self.conn.execute(
            "INSERT INTO alerts (asset, condition, threshold, currency, created_at) VALUES (?,?,?,?,?)",
            (asset.lower(), condition, threshold, currency.lower(), utcnow()),
        )
        self.conn.commit()
        return self.get_alert(cur.lastrowid)

    def get_alert(self, alert_id: int) -> Optional[Alert]:
        row = self.conn.execute("SELECT * FROM alerts WHERE id=?", (alert_id,)).fetchone()
        return self._alert(row) if row else None

    def list_alerts(self, only_active: bool = False) -> List[Alert]:
        sql = "SELECT * FROM alerts" + (" WHERE active=1" if only_active else "") + " ORDER BY id"
        return [self._alert(r) for r in self.conn.execute(sql)]

    def remove_alert(self, alert_id: int) -> bool:
        cur = self.conn.execute("DELETE FROM alerts WHERE id=?", (alert_id,))
        self.conn.commit()
        return cur.rowcount > 0

    def mark_triggered(self, alert_id: int) -> None:
        self.conn.execute(
            "UPDATE alerts SET active=0, triggered_at=? WHERE id=?", (utcnow(), alert_id)
        )
        self.conn.commit()

    @staticmethod
    def _alert(row) -> Alert:
        return Alert(
            id=row["id"], asset=row["asset"], condition=row["condition"],
            threshold=row["threshold"], currency=row["currency"],
            active=bool(row["active"]), created_at=row["created_at"],
            triggered_at=row["triggered_at"],
        )

    # -- prices ------------------------------------------------------------
    def record_price(self, asset: str, currency: str, price: float) -> None:
        self.conn.execute(
            "INSERT INTO prices (asset, currency, price, ts) VALUES (?,?,?,?)",
            (asset, currency, price, utcnow()),
        )
        self.conn.commit()

    def history(self, asset: str, limit: int = 20) -> List[PricePoint]:
        rows = self.conn.execute(
            "SELECT * FROM prices WHERE asset=? ORDER BY id DESC LIMIT ?",
            (asset.lower(), limit),
        ).fetchall()
        return [PricePoint(r["asset"], r["currency"], r["price"], r["ts"]) for r in rows]

    def all_history(self, asset: Optional[str] = None) -> List[PricePoint]:
        if asset:
            rows = self.conn.execute(
                "SELECT * FROM prices WHERE asset=? ORDER BY id", (asset.lower(),)
            ).fetchall()
        else:
            rows = self.conn.execute("SELECT * FROM prices ORDER BY id").fetchall()
        return [PricePoint(r["asset"], r["currency"], r["price"], r["ts"]) for r in rows]
