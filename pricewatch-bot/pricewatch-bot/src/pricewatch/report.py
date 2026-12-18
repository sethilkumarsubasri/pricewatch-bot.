"""Reporting: summary statistics and CSV export."""
from __future__ import annotations

import csv
from collections import defaultdict
from typing import Dict, List, Optional

from .storage import Storage


def summarize(storage: Storage, asset: Optional[str] = None) -> List[Dict]:
    grouped = defaultdict(list)
    for p in storage.all_history(asset):
        grouped[(p.asset, p.currency)].append(p)
    rows = []
    for (name, currency), points in sorted(grouped.items()):
        prices = [p.price for p in points]
        first, last = prices[0], prices[-1]
        rows.append({
            "asset": name, "currency": currency, "samples": len(prices),
            "min": min(prices), "max": max(prices),
            "avg": sum(prices) / len(prices), "last": last,
            "change_pct": ((last - first) / first * 100) if first else 0.0,
        })
    return rows


def format_summary(rows: List[Dict]) -> str:
    if not rows:
        return "No price data yet. Run `pricewatch check` first."
    header = f"{'ASSET':<12}{'CUR':<5}{'N':>4}{'MIN':>12}{'MAX':>12}{'AVG':>12}{'LAST':>12}{'CHG%':>9}"
    lines = [header, "-" * len(header)]
    for r in rows:
        lines.append(
            f"{r['asset']:<12}{r['currency']:<5}{r['samples']:>4}{r['min']:>12,.2f}"
            f"{r['max']:>12,.2f}{r['avg']:>12,.2f}{r['last']:>12,.2f}{r['change_pct']:>8.2f}%"
        )
    return "\n".join(lines)


def export_csv(storage: Storage, path: str, asset: Optional[str] = None) -> int:
    points = storage.all_history(asset)
    with open(path, "w", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh)
        writer.writerow(["timestamp_utc", "asset", "currency", "price"])
        for p in points:
            writer.writerow([p.ts, p.asset, p.currency, p.price])
    return len(points)
