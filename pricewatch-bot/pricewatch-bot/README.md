# pricewatch — Real-Time Crypto Price Alert Bot

[![CI](https://github.com/YOUR-USERNAME/pricewatch-bot/actions/workflows/ci.yml/badge.svg)](https://github.com/YOUR-USERNAME/pricewatch-bot/actions)

Enterprise Python Automation Capstone Project (Raptek internship).

`pricewatch` polls a live price API on a schedule, stores every price in SQLite,
evaluates your alert rules, and notifies you via console, webhook (Slack/Discord)
and/or email. It is a pure-standard-library, installable CLI package.

## Features

- **Backend API integration** – CoinGecko public API with retry + backoff; swappable provider interface
- **Data processing** – price history in SQLite, summary stats (min/max/avg/last/% change), CSV export
- **Automated scheduling** – `run` loop with configurable interval, crash-safe jobs, graceful Ctrl+C / SIGTERM shutdown
- **Multi-channel notifications** – console, webhook, SMTP email; one failing channel never blocks the others
- **Packaging** – `pyproject.toml`, `pricewatch` console command, `python -m pricewatch`
- **Quality** – 11 unit/integration tests, GitHub Actions CI, zero runtime dependencies

## Architecture

```mermaid
flowchart LR
    CLI[cli.py<br/>argparse] --> SCH[scheduler.py<br/>interval loop]
    CLI --> ST[(storage.py<br/>SQLite)]
    CLI --> REP[report.py<br/>stats + CSV]
    SCH --> ENG[engine.py<br/>check_once]
    ENG --> PRV[providers.py<br/>CoinGecko / Mock]
    ENG --> ST
    ENG --> NOT[notifiers.py<br/>Console / Webhook / Email]
    CFG[config.py<br/>JSON + env] --> CLI
    PRV -- HTTPS --> API[(CoinGecko API)]
    REP --> ST
```

### One check cycle

```mermaid
sequenceDiagram
    participant S as Scheduler
    participant E as Engine
    participant P as Provider
    participant D as SQLite
    participant N as Notifiers
    S->>E: check_once()
    E->>D: load active alerts
    E->>P: get_prices(assets, currency)
    P-->>E: {asset: price}
    E->>D: record prices
    loop each alert
        E->>E: is_triggered?
        E->>D: mark_triggered (one-shot)
        E->>N: send(subject, body)
    end
```

## Project layout

```
pricewatch-bot/
├── pyproject.toml          # packaging + console entry point
├── README.md
├── LICENSE
├── pricewatch.example.json # sample config
├── src/pricewatch/
│   ├── cli.py              # argparse commands
│   ├── config.py           # JSON + env config
│   ├── engine.py           # fetch -> store -> evaluate -> notify
│   ├── providers.py        # CoinGecko + Mock providers
│   ├── storage.py          # SQLite alerts & price history
│   ├── notifiers.py        # console / webhook / email
│   ├── scheduler.py        # automated scheduling loop
│   ├── report.py           # statistics + CSV export
│   └── models.py
├── tests/test_pricewatch.py
├── docs/usage_examples.md
└── .github/workflows/ci.yml
```

## Installation

```bash
git clone https://github.com/YOUR-USERNAME/pricewatch-bot.git
cd pricewatch-bot
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -e ".[dev]"
```

## Usage

```bash
pricewatch add bitcoin above 100000          # alert when BTC >= 100,000 USD
pricewatch add ethereum below 2000 --currency usd
pricewatch list
pricewatch check                              # one cycle now
pricewatch run --interval 60                  # run forever, every 60 s
pricewatch history bitcoin --limit 5
pricewatch report                             # summary table
pricewatch report --csv prices.csv            # export
pricewatch remove 2
```

Try it offline (no internet needed) with the built-in simulator:

```bash
pricewatch --provider mock --db demo.db add bitcoin above 1
pricewatch --provider mock --db demo.db run --interval 1 --max-runs 3
```

Sample output:

```
Created alert #1: bitcoin above 20000 USD
INFO Starting scheduler (every 1s). Ctrl+C to stop.
INFO Cycle complete: 0 alert(s) fired
ASSET       CUR     N         MIN         MAX         AVG        LAST     CHG%
bitcoin     usd     3    2,739.75    2,778.63    2,765.21    2,778.63    0.05%
```

## Configuration

Copy `pricewatch.example.json` to `pricewatch.json`. Secrets can be set via env vars:

| Variable | Purpose |
|---|---|
| `PRICEWATCH_DB` | SQLite path |
| `PRICEWATCH_WEBHOOK_URL` | Slack/Discord webhook |
| `PRICEWATCH_SMTP_PASSWORD` | SMTP password |

## Testing

```bash
pytest -q        # or: PYTHONPATH=src python -m unittest discover -s tests
```

## Design decisions

- **One-shot alerts**: an alert deactivates after firing so you are never spammed every interval.
- **Provider interface**: add Binance/Yahoo Finance by subclassing `PriceProvider`.
- **Resilience**: API failures are retried and logged; the scheduler survives job crashes.
- **No dependencies**: `urllib`, `sqlite3`, `smtplib`, `argparse` only.

## License

MIT
