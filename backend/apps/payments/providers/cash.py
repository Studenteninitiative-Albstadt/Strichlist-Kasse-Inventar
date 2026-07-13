"""Cash provider — the only one wired today. No external integration."""

from __future__ import annotations

from decimal import Decimal

from .base import PaymentProviderStrategy, PaymentResult


class CashProvider(PaymentProviderStrategy):
    code = "cash"

    def authorize(self, amount: Decimal, currency: str = "EUR") -> PaymentResult:
        return PaymentResult(ok=True, detail="Bargeld — keine Autorisierung nötig.")

    def capture(self, provider_ref: str) -> PaymentResult:
        return PaymentResult(ok=True, provider_ref=provider_ref)
