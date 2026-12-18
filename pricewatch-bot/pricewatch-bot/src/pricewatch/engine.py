"""Core logic: fetch prices, store them, evaluate alerts, notify."""
from __future__ import annotations

import logging
from collections import defaultdict
from dataclasses import dataclass
from typing import Dict, List, Sequence

from .models import Alert
from .notifiers import Notifier
from .providers import PriceProvider, ProviderError
from .storage import Storage

log = logging.getLogger(__name__)


def is_triggered(alert: Alert, price: float) -> bool:
    if alert.condition == "above":
        return price >= alert.threshold
    if alert.condition == "below":
        return price <= alert.threshold
    return False


@dataclass
class TriggerEvent:
    alert: Alert
    price: float


def check_once(storage: Storage, provider: PriceProvider, notifiers: Sequence[Notifier]) -> List[TriggerEvent]:
    """Run one full cycle. Returns the alerts that fired."""
    active = storage.list_alerts(only_active=True)
    if not active:
        log.info("No active alerts.")
        return []

    by_currency: Dict[str, List[Alert]] = defaultdict(list)
    for alert in active:
        by_currency[alert.currency].append(alert)

    fired: List[TriggerEvent] = []
    for currency, alerts in by_currency.items():
        assets = {a.asset for a in alerts}
        try:
            prices = provider.get_prices(assets, currency)
        except ProviderError as exc:
            log.error("Skipping %s cycle: %s", currency, exc)
            continue
        for asset, price in prices.items():
            storage.record_price(asset, currency, price)
        for alert in alerts:
            price = prices.get(alert.asset)
            if price is None:
                log.warning("No price returned for '%s'", alert.asset)
                continue
            if is_triggered(alert, price):
                storage.mark_triggered(alert.id)
                event = TriggerEvent(alert, price)
                fired.append(event)
                _notify(notifiers, event)
    return fired


def _notify(notifiers: Sequence[Notifier], event: TriggerEvent) -> None:
    a = event.alert
    subject = f"Price alert #{a.id}: {a.asset.upper()} is {a.condition} {a.threshold:g}"
    body = f"{a.asset} is now {event.price:,.2f} {a.currency.upper()} (rule: {a.describe()})"
    for notifier in notifiers:
        try:
            notifier.send(subject, body)
        except Exception as exc:  # one broken channel must not stop the others
            log.error("%s failed: %s", type(notifier).__name__, exc)
