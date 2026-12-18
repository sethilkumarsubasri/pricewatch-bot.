# Usage examples

## Slack / Discord alerts
```bash
export PRICEWATCH_WEBHOOK_URL="https://hooks.slack.com/services/XXX/YYY/ZZZ"
pricewatch add solana above 300
pricewatch run --interval 30
```

## Run in the background (Linux)
```bash
nohup pricewatch run --interval 60 > pricewatch.log 2>&1 &
```

## Run via cron instead of the built-in scheduler
```
*/5 * * * * cd /path/to/project && .venv/bin/pricewatch check
```

## Exit codes
0 = success, 1 = not found, 2 = invalid input/config.
