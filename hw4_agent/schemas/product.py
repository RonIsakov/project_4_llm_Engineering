"""Product catalog record parsed from a product_data.csv row."""
from __future__ import annotations

import re
from typing import Optional

from pydantic import BaseModel

_DISCLAIMER_MARKER = "See our disclaimer |"


def _strip_disclaimer(description: str) -> str:
    """Returns the description without the leading boilerplate disclaimer."""
    return description.split(_DISCLAIMER_MARKER, 1)[-1].strip()


def _parse_price(value) -> Optional[float]:
    """Parses a price cell to float, tolerating '$', commas, and blanks."""
    cleaned = re.sub(r"[^0-9.]", "", str(value or ""))
    try:
        return float(cleaned) if cleaned else None
    except ValueError:
        return None


def _parse_bool(value) -> bool:
    return str(value).strip().lower() in {"true", "1", "yes"}


class ProductRecord(BaseModel):
    uniq_id: str
    name: str
    description: str
    list_price: Optional[float]
    sale_price: Optional[float]
    brand: str
    gtin: str
    category: str
    available: bool

    @classmethod
    def from_row(cls, row: dict) -> "ProductRecord":
        return cls(
            uniq_id=row.get("Uniq Id", ""),
            name=row.get("Product Name", ""),
            description=_strip_disclaimer(row.get("Description", "")),
            list_price=_parse_price(row.get("List Price")),
            sale_price=_parse_price(row.get("Sale Price")),
            brand=row.get("Brand", ""),
            gtin=str(row.get("Gtin", "")),
            category=row.get("Category", ""),
            available=_parse_bool(row.get("Available")),
        )
