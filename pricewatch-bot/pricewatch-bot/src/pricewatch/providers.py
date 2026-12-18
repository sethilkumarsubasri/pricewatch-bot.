"""Price providers (backend API integration)."""
from __future__ import annotations

import json
import logging
import random
import time
import urllib.error
import urllib.parse
import urllib.request
import zlib
from abc import ABC, abstractmethod
from typing import Dict, Iterable

log = logging.getLogger(__name__)


class ProviderError(RuntimeError):
    """Raised when prices cannot be fetched."""


class PriceProvider(ABC):
    @abstractmethod
    def get_prices(self, assets: Iterable[str], currency: str) -> Dict[str, float]:
        """Return {asset: price}. Missing assets are simply omitted."""


class CoinGeckoProvider(PriceProvider):
    """Live prices from the free CoinGecko public API (no key needed)."""

    BASE_URL = "https://api.coingecko.com/api/v3/simple/price"

    def __init__(self, retries: int = 3, backoff: float = 2.0, timeout: float = 10.0):
        self.retries = retries
        self.backoff = backoff
        self.timeout = timeout

    def get_prices(self, assets, currency):
        assets = sorted(set(a.lower() for a in assets))
        if not assets:
            return {}
        query = urllib.parse.urlencode(
            {"ids": ",".join(assets), "vs_currencies": currency.lower()}
        )
        url = f"{self.BASE_URL}?{query}"
        last_exc = None
        for attempt in range(1, self.retries + 1):
            try:
                req = urllib.request.Request(url, headers={"User-Agent": "pricewatch/1.0"})
                with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                    data = json.loads(resp.read().decode("utf-8"))
                return {
                    a: float(data[a][currency.lower()])
                    for a in assets
                    if a in data and currency.lower() in data[a]
                }
            except (urllib.error.URLError, TimeoutError, ValueError) as exc:
                last_exc = exc
                log.warning("Fetch attempt %d/%d failed: %s", attempt, self.retries, exc)
                if attempt < self.retries:
                    time.sleep(self.backoff * attempt)
        raise ProviderError(f"Could not fetch prices: {last_exc}")


class MockProvider(PriceProvider):
    """Deterministic random-walk prices for demos and offline tests."""

    def __init__(self, seed: int = 42, volatility: float = 0.03):
        self._rng = random.Random(seed)
        self._volatility = volatility
        self._state: Dict[str, float] = {}

    def get_prices(self, assets, currency):
        out = {}
        for asset in sorted(set(a.lower() for a in assets)):
            if asset not in self._state:
                self._state[asset] = 100.0 + (zlib.crc32(asset.encode()) % 50000) / 10
            self._state[asset] *= 1 + self._rng.uniform(-self._volatility, self._volatility)
            out[asset] = round(self._state[asset], 2)
        return out


def get_provider(name: str) -> PriceProvider:
    name = name.lower()
    if name == "coingecko":
        return CoinGeckoProvider()
    if name == "mock":
        return MockProvider()
    raise ValueError(f"Unknown provider '{name}' (choose coingecko or mock)")
