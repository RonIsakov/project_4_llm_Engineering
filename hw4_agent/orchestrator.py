"""Generate -> review -> bounded revise, all sharing one CallBudget."""
from __future__ import annotations

from .agent import run_react
from .guardrails.reviewer import review_answer
from .logger import get_logger
from .schemas.runtime import CallBudget

_log = get_logger()

# Policy 7: the exact wording required when nothing matches.
NO_MATCH_LINE = "We have no product available today that fits your request"


def _snap_no_match(answer: str) -> str:
    """Normalize a near-exact no-match decline to the exact policy-7 line."""
    if answer.strip().rstrip(".!").strip().lower() == NO_MATCH_LINE.lower():
        return NO_MATCH_LINE
    return answer


def _critique(issues) -> str:
    bullets = "\n".join(f"- {i}" for i in issues) or "- (unspecified)"
    return (
        "A policy review found problems with your previous answer:\n"
        f"{bullets}\n"
        "Revise the answer to fix them. Re-check the catalog or customer with tools if needed, "
        "follow every policy, and output only the corrected final answer."
    )


def orchestrate(app, question, *, generate=run_react, review=review_answer) -> str:
    """Run the ReAct loop, then review-and-revise up to max_revise_rounds."""
    budget = CallBudget(app.settings.max_llm_calls, app.settings.max_tool_calls)
    messages = [
        {"role": "system", "content": app.system_prompt},
        {"role": "user", "content": question},
    ]
    answer, trace = generate(app, messages, budget)
    _log.info("draft: %s", (answer or "")[:300])
    for round_no in range(app.settings.max_revise_rounds):
        if not budget.can_llm():
            break
        result = review(app, question, answer, trace, budget)
        _log.info("review ok=%s issues=%s", result.ok, result.issues)
        if result.ok or not budget.can_llm():
            break
        _log.info("revising (round %d)", round_no + 1)
        messages.append({"role": "user", "content": _critique(result.issues)})
        answer, more = generate(app, messages, budget)
        trace = trace + more
    _log.info("budget used: %d LLM / %d tool", budget.llm_used, budget.tool_used)
    return _snap_no_match(answer)
