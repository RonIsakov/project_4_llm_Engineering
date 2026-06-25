"""Per-tool argument and result models."""
from __future__ import annotations

from typing import Optional

from pydantic import BaseModel

from .customer import CustomerAccount
from .product import ProductRecord


class SearchProductsArgs(BaseModel):
    query: str
    k: Optional[int] = None
    on_sale: Optional[bool] = None  # True: keep only discounted hits (sale<list)


class FilterProductsArgs(BaseModel):
    max_price: Optional[float] = None  # inclusive: sale price <= value
    min_price: Optional[float] = None  # inclusive: sale price >= value
    max_price_exclusive: Optional[float] = None  # strict: sale price < value
    min_price_exclusive: Optional[float] = None  # strict: sale price > value
    brand: Optional[str] = None
    category: Optional[str] = None
    available: Optional[bool] = None
    name_contains: Optional[str] = None
    on_sale: Optional[bool] = None  # True: only sale<list; False: only sale>=list


class GetCustomerArgs(BaseModel):
    email: Optional[str] = None
    name: Optional[str] = None


class AuthenticateArgs(BaseModel):
    email: str
    pw: str


class CalculatorArgs(BaseModel):
    expression: str


class ProductView(BaseModel):
    """The product fields shown to the LLM (description truncated)."""

    uniq_id: str
    name: str
    sale_price: Optional[float]
    list_price: Optional[float]
    brand: str
    category: str
    available: bool
    description: str

    @classmethod
    def from_record(cls, p: ProductRecord, desc_chars: Optional[int]) -> "ProductView":
        return cls(
            uniq_id=p.uniq_id,
            name=p.name,
            sale_price=p.sale_price,
            list_price=p.list_price,
            brand=p.brand,
            category=p.category,
            available=p.available,
            description=p.description[:desc_chars],
        )


class AuthResult(BaseModel):
    authenticated: bool
    account: Optional[CustomerAccount] = None
