"""Load and filter the product catalog with the standard library only."""
from __future__ import annotations

import csv
from typing import List, Optional, Sequence

from ..schemas.product import ProductRecord


def load_catalog(csv_path: str) -> List[ProductRecord]:
    """Reads product_data.csv into ProductRecord objects."""
    with open(csv_path, encoding="utf-8", newline="") as f:
        return [ProductRecord.from_row(row) for row in csv.DictReader(f)]


def is_on_sale(p: ProductRecord) -> bool:
    """True when the item is genuinely marked down: Sale Price below List Price.

    A missing list or sale price counts as not on sale. Single source of the
    "on sale" definition, shared by the structured filter and semantic search.
    """
    return (p.list_price is not None and p.sale_price is not None
            and p.sale_price < p.list_price)


def category_exists(products: Sequence[ProductRecord], category: str) -> bool:
    """True if any product's category path contains the token (case-insensitive)."""
    token = category.strip().lower()
    return any(token in p.category.lower() for p in products)


def filter_products(
    products: Sequence[ProductRecord],
    *,
    max_price: Optional[float] = None,
    min_price: Optional[float] = None,
    max_price_exclusive: Optional[float] = None,
    min_price_exclusive: Optional[float] = None,
    brand: Optional[str] = None,
    category: Optional[str] = None,
    available: Optional[bool] = None,
    name_contains: Optional[str] = None,
    on_sale: Optional[bool] = None,
) -> List[ProductRecord]:
    """Returns products matching every supplied constraint; price uses Sale Price.

    max_price/min_price are inclusive (<=/>=); the _exclusive variants are strict
    (</>) for "less than"/"more than" wording. on_sale keeps only genuinely
    marked-down items (Sale Price below List Price) when True, only non-discounted
    items when False; an item missing either price is treated as not on sale.
    """
    results = []
    for p in products:
        if max_price is not None and (p.sale_price is None or p.sale_price > max_price):
            continue
        if min_price is not None and (p.sale_price is None or p.sale_price < min_price):
            continue
        if max_price_exclusive is not None and (p.sale_price is None or p.sale_price >= max_price_exclusive):
            continue
        if min_price_exclusive is not None and (p.sale_price is None or p.sale_price <= min_price_exclusive):
            continue
        if brand is not None and p.brand.strip().lower() != brand.strip().lower():
            continue
        if category is not None and category.strip().lower() not in p.category.lower():
            continue
        if name_contains is not None:
            # Match when EVERY whitespace-separated word appears in the name (in any
            # order, not necessarily adjacent). A plain contiguous-substring match
            # would miss a multi-word query whose words are interleaved in the name
            # (e.g. "digital thermometer" vs "Digital LCD ... Temperature Thermometer").
            name_l = p.name.lower()
            if not all(word in name_l for word in name_contains.lower().split()):
                continue
        if available is not None and p.available is not available:
            continue
        if on_sale is not None and is_on_sale(p) is not on_sale:
            continue
        results.append(p)
    return results
