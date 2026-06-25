"""Customer views returned by tools. pw and age are never included."""
from __future__ import annotations

from typing import List

from pydantic import BaseModel


def _interests(rec: dict) -> List[str]:
    return rec.get("product-interests") or []


class CustomerInterests(BaseModel):
    """Non-sensitive view for gift lookups: name and interests only."""

    first_name: str
    last_name: str
    product_interests: List[str]

    @classmethod
    def from_record(cls, rec: dict) -> "CustomerInterests":
        return cls(
            first_name=rec.get("first_name", ""),
            last_name=rec.get("last_name", ""),
            product_interests=_interests(rec),
        )


class CustomerAccount(BaseModel):
    """Authenticated view: adds email and account status. Still no pw/age."""

    first_name: str
    last_name: str
    email: str
    status: str
    product_interests: List[str]

    @classmethod
    def from_record(cls, rec: dict) -> "CustomerAccount":
        return cls(
            first_name=rec.get("first_name", ""),
            last_name=rec.get("last_name", ""),
            email=rec.get("email", ""),
            status=rec.get("status", ""),
            product_interests=_interests(rec),
        )
