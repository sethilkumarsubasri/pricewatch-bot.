from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

CONDITIONS = ("above", "below")


@dataclass
class Alert:
    id: int
    asset: str
    condition: str
    threshold: float
    currency: str
    active: bool
    created_at: str
    triggered_at: Optional[str] = None

    def describe(self) -> str:
        return f"{self.asset} {self.condition} {self.threshold:g} {self.currency.upper()}"


@dataclass
class PricePoint:
    asset: str
    currency: str
    price: float
    ts: str
