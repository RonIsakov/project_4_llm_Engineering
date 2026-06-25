"""Verify a customer's identity and return their own account data."""
from __future__ import annotations

import re

from ..schemas.customer import CustomerAccount
from ..schemas.tool_io import AuthenticateArgs, AuthResult

NAME = "authenticate"
ARGS = AuthenticateArgs
DESCRIPTION = (
    "Verify a customer's identity with their email and password. This is the "
    "ONLY way to access a customer's own account data: on success it returns "
    "their status and interests (never the password or age). Call it before "
    "revealing anything about the customer's own account - their status, "
    "personalized discount, or interest-matched products. On failure it returns "
    "authenticated=false and no account data."
)


def run(app, args: AuthenticateArgs):
    pattern = {"$regex": f"^{re.escape(args.email)}$", "$options": "i"}
    rec = app.customers.find_one({"email": pattern})
    if rec and rec.get("pw") == args.pw:
        return AuthResult(authenticated=True, account=CustomerAccount.from_record(rec))
    return AuthResult(authenticated=False)
