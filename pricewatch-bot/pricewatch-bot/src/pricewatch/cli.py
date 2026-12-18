"""Command line interface (argparse)."""
from __future__ import annotations

import argparse
import logging
import sys
from typing import Optional, Sequence

from . import __version__
from .config import load_config
from .engine import check_once
from .notifiers import build_notifiers
from .providers import get_provider
from .report import export_csv, format_summary, summarize
from .scheduler import Scheduler
from .storage import Storage


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="pricewatch", description="Crypto price alert bot")
    p.add_argument("--version", action="version", version=f"pricewatch {__version__}")
    p.add_argument("--config", help="path to JSON config (default: ./pricewatch.json)")
    p.add_argument("--db", help="SQLite database path (overrides config)")
    p.add_argument("--provider", choices=["coingecko", "mock"], help="price source (overrides config)")
    p.add_argument("-v", "--verbose", action="store_true", help="debug logging")
    sub = p.add_subparsers(dest="command", required=True)

    add = sub.add_parser("add", help="create an alert, e.g. add bitcoin above 100000")
    add.add_argument("asset", help="CoinGecko id, e.g. bitcoin, ethereum")
    add.add_argument("condition", choices=["above", "below"])
    add.add_argument("threshold", type=float)
    add.add_argument("--currency", default="usd")

    ls = sub.add_parser("list", help="list alerts")
    ls.add_argument("--active", action="store_true", help="only active alerts")

    rm = sub.add_parser("remove", help="delete an alert")
    rm.add_argument("id", type=int)

    sub.add_parser("check", help="run one check cycle now")

    run = sub.add_parser("run", help="run continuously on a schedule")
    run.add_argument("--interval", type=int, help="seconds between checks")
    run.add_argument("--max-runs", type=int, help="stop after N cycles (useful for demos)")

    hist = sub.add_parser("history", help="show recent stored prices")
    hist.add_argument("asset")
    hist.add_argument("--limit", type=int, default=10)

    rep = sub.add_parser("report", help="summary statistics / CSV export")
    rep.add_argument("--asset")
    rep.add_argument("--csv", metavar="FILE", help="export raw history to CSV")
    return p


def main(argv: Optional[Sequence[str]] = None) -> int:
    args = build_parser().parse_args(argv)
    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
    )
    try:
        cfg = load_config(args.config)
        storage = Storage(args.db or cfg.db_path)
    except (ValueError, FileNotFoundError, OSError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    try:
        return _dispatch(args, cfg, storage)
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    finally:
        storage.close()


def _dispatch(args, cfg, storage) -> int:
    if args.command == "add":
        alert = storage.add_alert(args.asset, args.condition, args.threshold, args.currency)
        print(f"Created alert #{alert.id}: {alert.describe()}")
    elif args.command == "list":
        alerts = storage.list_alerts(only_active=args.active)
        if not alerts:
            print("No alerts.")
        for a in alerts:
            state = "active" if a.active else f"triggered {a.triggered_at}"
            print(f"#{a.id:<3} {a.describe():<35} [{state}]")
    elif args.command == "remove":
        ok = storage.remove_alert(args.id)
        print("Removed." if ok else f"No alert with id {args.id}.")
        return 0 if ok else 1
    elif args.command in ("check", "run"):
        provider = get_provider(args.provider or cfg.provider)
        notifiers = build_notifiers(cfg)

        def job():
            fired = check_once(storage, provider, notifiers)
            logging.info("Cycle complete: %d alert(s) fired", len(fired))
            return fired

        if args.command == "check":
            job()
        else:
            interval = args.interval or cfg.interval_seconds
            logging.info("Starting scheduler (every %ss). Ctrl+C to stop.", interval)
            Scheduler(job, interval).run(max_runs=args.max_runs)
    elif args.command == "history":
        points = storage.history(args.asset, args.limit)
        if not points:
            print("No history.")
        for p in points:
            print(f"{p.ts}  {p.asset:<10} {p.price:>14,.2f} {p.currency.upper()}")
    elif args.command == "report":
        if args.csv:
            n = export_csv(storage, args.csv, args.asset)
            print(f"Exported {n} rows to {args.csv}")
        else:
            print(format_summary(summarize(storage, args.asset)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
