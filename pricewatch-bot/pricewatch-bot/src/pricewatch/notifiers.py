"""Notification channels."""
from __future__ import annotations

import json
import logging
import smtplib
import urllib.request
from email.message import EmailMessage
from typing import List

from .config import Config

log = logging.getLogger(__name__)


class Notifier:
    def send(self, subject: str, body: str) -> None:  # pragma: no cover - interface
        raise NotImplementedError


class ConsoleNotifier(Notifier):
    def send(self, subject: str, body: str) -> None:
        print(f"\U0001F514 {subject}\n   {body}")


class WebhookNotifier(Notifier):
    """POSTs JSON; works with Slack/Discord-style incoming webhooks."""

    def __init__(self, url: str, timeout: float = 10.0):
        self.url, self.timeout = url, timeout

    def send(self, subject: str, body: str) -> None:
        payload = json.dumps({"text": f"{subject}\n{body}", "content": f"{subject}\n{body}"}).encode()
        req = urllib.request.Request(
            self.url, data=payload, headers={"Content-Type": "application/json"}, method="POST"
        )
        urllib.request.urlopen(req, timeout=self.timeout).read()


class EmailNotifier(Notifier):
    def __init__(self, smtp_cfg):
        self.cfg = smtp_cfg

    def send(self, subject: str, body: str) -> None:
        msg = EmailMessage()
        msg["Subject"], msg["From"], msg["To"] = subject, self.cfg.sender, self.cfg.recipient
        msg.set_content(body)
        with smtplib.SMTP(self.cfg.host, self.cfg.port, timeout=15) as server:
            if self.cfg.use_tls:
                server.starttls()
            if self.cfg.user:
                server.login(self.cfg.user, self.cfg.password)
            server.send_message(msg)


def build_notifiers(cfg: Config) -> List[Notifier]:
    notifiers: List[Notifier] = [ConsoleNotifier()]
    if cfg.webhook_url:
        notifiers.append(WebhookNotifier(cfg.webhook_url))
    if cfg.smtp.enabled:
        notifiers.append(EmailNotifier(cfg.smtp))
    return notifiers
