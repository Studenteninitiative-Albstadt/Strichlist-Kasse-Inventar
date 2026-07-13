"""Payment provider strategies.

Register new providers here. Adding SumUp = drop a `sumup.py` implementing the
`PaymentProviderStrategy` interface and add the enum value in models.PaymentProvider.
"""

from .base import PaymentProviderStrategy
from .cash import CashProvider

__all__ = ["PaymentProviderStrategy", "CashProvider"]
