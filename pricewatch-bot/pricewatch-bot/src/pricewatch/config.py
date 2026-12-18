"""Configuration loading: defaults -> JSON file -> environment variables."""
from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional


@dataclass
class SmtpConfig:
    host: str = ""
    port: int = 587
    user: str = ""
    password: str = ""
    sender: str = ""
    recipient: str = ""
    use_tls: bool = True

    @property
    def enabled(self) -> bool:
        return bool(self.host and self.sender and self.recipient)


@dataclass
class Config:
    provider: str = "coingecko"
    db_path: str = "pricewatch.db"
    interval_seconds: int = 60
    webhook_url: str = ""
    smtp: SmtpConfig = field(default_factory=SmtpConfig)


def load_config(path: Optional[str] = None) -> Config:
    cfg = Config()
    candidate = Path(path) if path else Path("pricewatch.json")
    if candidate.exists():
        try:
            raw = json.loads(candidate.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            raise ValueError(f"Invalid JSON in {candidate}: {exc}") from exc
        for key in ("provider", "db_path", "interval_seconds", "webhook_url"):
            if key in raw:
                setattr(cfg, key, raw[key])
        for key, value in (raw.get("smtp") or {}).items():
            if hasattr(cfg.smtp, key):
                setattr(cfg.smtp, key, value)
    elif path:
        raise FileNotFoundError(f"Config file not found: {path}")

    # Environment overrides (keep secrets out of files).
    cfg.db_path = os.environ.get("PRICEWATCH_DB", cfg.db_path)
    cfg.webhook_url = os.environ.get("PRICEWATCH_WEBHOOK_URL", cfg.webhook_url)
    cfg.smtp.password = os.environ.get("PRICEWATCH_SMTP_PASSWORD", cfg.smtp.password)
    if cfg.interval_seconds < 1:
        raise ValueError("interval_seconds must be >= 1")
    return cfg
