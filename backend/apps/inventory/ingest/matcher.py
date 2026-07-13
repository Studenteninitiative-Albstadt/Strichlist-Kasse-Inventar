"""Fuzzy auto-matching of parsed invoice line descriptions to StockItems.

Supplier invoices spell article names differently from how the bar names its
StockItems (abbreviations, word order, casing). On upload we make a best-effort
guess so the human review step starts with sensible pre-fills; the user can still
override every match before posting.

The matching is stdlib-only (difflib.SequenceMatcher), case-insensitive and
token-aware: we compare normalised whole strings *and* sorted-token strings and
keep the higher ratio. Both the StockItem.name and the name of its linked
catalog Product are considered as candidate labels for the same item.
"""

from __future__ import annotations

import re
from difflib import SequenceMatcher

# Minimum similarity (0..1) for a description to be considered a match.
MATCH_THRESHOLD = 0.6


def _normalize(text: str) -> str:
    """Lowercase, collapse non-alphanumerics to single spaces, strip."""
    return re.sub(r"[^0-9a-zäöüß]+", " ", (text or "").lower()).strip()


def _ratio(a: str, b: str) -> float:
    """Best of whole-string and sorted-token similarity between two labels."""
    na, nb = _normalize(a), _normalize(b)
    if not na or not nb:
        return 0.0
    whole = SequenceMatcher(None, na, nb).ratio()
    ta = " ".join(sorted(na.split()))
    tb = " ".join(sorted(nb.split()))
    token = SequenceMatcher(None, ta, tb).ratio()
    return max(whole, token)


def _candidate_labels(item) -> list[str]:
    """Labels to compare against for one StockItem: its name + linked product."""
    labels = []
    if getattr(item, "name", None):
        labels.append(item.name)
    product = getattr(item, "product", None)
    if product is not None and getattr(product, "name", None):
        labels.append(product.name)
    return labels


def match_stock_item(description: str, items):
    """Return the best-matching StockItem for `description`, or None.

    `items` is any iterable of StockItem instances. Returns the item whose name
    (or linked catalog Product name) is most similar to `description`, provided
    the similarity is >= MATCH_THRESHOLD; otherwise None.
    """
    if not description:
        return None

    best_item = None
    best_ratio = 0.0
    for item in items:
        for label in _candidate_labels(item):
            r = _ratio(description, label)
            if r > best_ratio:
                best_ratio = r
                best_item = item

    if best_item is not None and best_ratio >= MATCH_THRESHOLD:
        return best_item
    return None
