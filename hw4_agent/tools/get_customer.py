"""Look up a customer by email or full name. Returns only non-sensitive info."""
from __future__ import annotations

import re

from ..schemas.customer import CustomerInterests
from ..schemas.tool_io import GetCustomerArgs

NAME = "get_customer"
ARGS = GetCustomerArgs
DESCRIPTION = (
    "Look up a customer by email or full name and return ONLY non-sensitive "
    "info: their name and product interests. Never returns the password, age, "
    "or account status. Use it to fetch another person's interests for a gift "
    "(allowed). For the customer's OWN account data (e.g. their status), use "
    "authenticate instead - that requires their password."
)


def _ci(value: str) -> dict:
    return {"$regex": f"^{re.escape(value)}$", "$options": "i"}


def _find(coll, email, name):
    if email:
        return coll.find_one({"email": _ci(email)})
    if name:
        parts = name.split()
        if len(parts) >= 2:
            return coll.find_one({"first_name": _ci(parts[0]), "last_name": _ci(" ".join(parts[1:]))})
    return None


def run(app, args: GetCustomerArgs):
    rec = _find(app.customers, args.email, args.name)
    if rec is None:
        return {"found": False}
    return CustomerInterests.from_record(rec)
