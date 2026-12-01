"""Turn raw scraped strings into checked clean records."""

from __future__ import annotations

import re
from decimal import Decimal, InvalidOperation

from pydantic import ValidationError

from extract import RawBook
from schema import BookRecord

PRICE_PATTERN = re.compile(r"£\s*(\d+(?:\.\d{1,2})?)")


class NormalizationError(ValueError):
    """Raised when a raw field cannot be cleaned safely."""


def price_to_gbp(price_text: str) -> float:
    """Convert '£51.77' to 51.77 without guessing when no number exists."""
    match = PRICE_PATTERN.search(price_text or "")
    if not match:
        raise NormalizationError(f"cannot parse price_text: {price_text!r}")
    try:
        return float(Decimal(match.group(1)))
    except InvalidOperation as exc:
        raise NormalizationError(f"cannot parse price_text: {price_text!r}") from exc


def normalize(raw: RawBook) -> dict:
    """Return a validated JSON-ready record, or raise with a clear reason."""
    data = raw.as_dict()
    data["price_gbp"] = price_to_gbp(raw.price_text)
    try:
        return BookRecord.model_validate(data).model_dump(mode="json")
    except ValidationError as exc:
        reasons = "; ".join(
            f"{'.'.join(str(part) for part in error['loc'])}: {error['msg']}"
            for error in exc.errors()
        )
        raise NormalizationError(reasons) from exc
