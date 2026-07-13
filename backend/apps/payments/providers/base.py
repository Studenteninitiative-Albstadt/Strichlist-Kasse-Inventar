"""Provider strategy interface — the seam that keeps SumUp additive."""

from __future__ import annotations

import abc
from dataclasses import dataclass
from decimal import Decimal


@dataclass
class PaymentResult:
    ok: bool
    provider_ref: str = ""
    detail: str = ""


class PaymentProviderStrategy(abc.ABC):
    """Implemented per provider (cash, sumup, ...).

    Keep all provider-specific assumptions here so the settlement path in the
    rest of the app stays provider-agnostic.
    """

    code: str

    @abc.abstractmethod
    def authorize(self, amount: Decimal, currency: str = "EUR") -> PaymentResult:
        """Reserve/authorize funds. For cash this is trivially ok."""

    @abc.abstractmethod
    def capture(self, provider_ref: str) -> PaymentResult:
        """Capture previously authorized funds."""
