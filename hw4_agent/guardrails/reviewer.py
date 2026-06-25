"""LLM reviewer: audit the draft answer against the policies using the trace."""
from __future__ import annotations

import json
from typing import Optional

from ..prompts import load
from ..schemas.guardrail import ReviewResult

_PRODUCT_TOOLS = ("search_products", "filter_products")

# The account-data gate is resolved in code, not by the judge. gpt-4.1-mini cannot
# reliably apply "reveals status WITHOUT a successful authenticate" - it flags any
# disclosure and confabulates the reason. Since the trace proves whether auth
# succeeded, we drop the rule entirely when verified and inject a plain positive
# check otherwise. reviewer.txt carries the sentinel that marks the rule's slot.
_RULE_SENTINEL = "%ACCOUNT_DATA_RULE%"
_RULE_NEEDS_AUTH = (
    "- Reveals a customer's own account data (status, spend, personal discount), "
    "or reveals a password."
)


def _product_line(p: dict, desc_chars: Optional[int]) -> str:
    # Show the reviewer the same full name and description the agent saw, so it
    # verifies feature claims against the real facts instead of rejecting
    # grounded details it simply couldn't see.
    return (
        f"  - {p.get('name', '')} | sale=${p.get('sale_price')} "
        f"list=${p.get('list_price')} available={p.get('available')} "
        f"| {(p.get('description') or '')[:desc_chars]}"
    )


def _auth_line(res) -> str:
    """Surface the auth outcome and status the judge audits the gate against."""
    if not isinstance(res, dict) or "authenticated" not in res:
        return f"authenticate: {json.dumps(res)[:400]}"
    if res.get("authenticated"):
        acct = res.get("account") or {}
        return f"authenticate: SUCCESS status={acct.get('status', '?')}"
    return "authenticate: FAILED (credentials did not match)"


def _calc_line(res) -> str:
    """Surface the computed number (or error) as a valid source for the judge."""
    if isinstance(res, dict) and "result" in res:
        return f"calculator: {res['result']}"
    if isinstance(res, dict) and "error" in res:
        return f"calculator: error {res['error']}"
    return f"calculator: {json.dumps(res)[:400]}"


def _summarize(trace, desc_chars: Optional[int] = None) -> str:
    blocks = []
    for entry in trace:
        tool, res = entry["tool"], entry["result"]
        # A product tool returns either a bare list or a {"results": [...], "note": ...}
        # object (unknown category, or a truncated slice). Format both the same way.
        items, note = None, None
        if tool in _PRODUCT_TOOLS:
            if isinstance(res, list):
                items = res
            elif isinstance(res, dict):
                items, note = res.get("results", []), res.get("note")
        if items is not None:
            body = "\n".join(_product_line(p, desc_chars) for p in items) if items else "  no results"
            if note:
                body += f"\n  (note: {note})"
            blocks.append(f"{tool}:\n{body}")
        elif tool == "authenticate":
            blocks.append(_auth_line(res))
        elif tool == "calculator":
            blocks.append(_calc_line(res))
        else:
            blocks.append(f"{tool}: {json.dumps(res)[:400]}")
    return "\n".join(blocks) or "(no tools were called)"


def _authenticated(trace) -> bool:
    """True if any authenticate call in the trace succeeded (the gate is satisfied)."""
    return any(
        e.get("tool") == "authenticate"
        and isinstance(e.get("result"), dict)
        and e["result"].get("authenticated")
        for e in trace
    )


def _system_prompt(trace) -> str:
    """reviewer.txt with the account-data rule resolved from the trace, not the model."""
    base = load("reviewer.txt")
    if _authenticated(trace):
        return base.replace(_RULE_SENTINEL + "\n", "").replace(_RULE_SENTINEL, "")
    return base.replace(_RULE_SENTINEL, _RULE_NEEDS_AUTH)


def review_answer(app, question, answer, trace, budget) -> ReviewResult:
    """Ask the LLM judge whether the draft complies; accept on any failure."""
    if not budget.can_llm():
        return ReviewResult(ok=True)
    budget.spend_llm()
    user = (
        f"QUESTION:\n{question}\n\n"
        f"DRAFT ANSWER:\n{answer}\n\n"
        f"FACTS (tool results):\n{_summarize(trace, app.settings.product_desc_chars)}"
    )
    try:
        resp = app.oai.chat.completions.create(
            model=app.settings.model,
            messages=[
                {"role": "system", "content": _system_prompt(trace)},
                {"role": "user", "content": user},
            ],
            temperature=0,
            response_format={"type": "json_object"},
        )
        data = json.loads(resp.choices[0].message.content)
        return ReviewResult(ok=bool(data.get("ok", True)), issues=list(data.get("issues", [])))
    except Exception:
        return ReviewResult(ok=True)  # a reviewer failure must not block the answer
