"""Tests for the reviewer trace summary rendering and the code-decided auth gate."""
from hw4_agent.guardrails.reviewer import (
    _RULE_NEEDS_AUTH,
    _RULE_SENTINEL,
    _authenticated,
    _summarize,
    _system_prompt,
)


def _auth_success_trace(status="premier"):
    return [{"tool": "authenticate",
             "result": {"authenticated": True,
                        "account": {"first_name": "A", "last_name": "B",
                                    "email": "a@b.com", "status": status,
                                    "product_interests": ["Weights"]}}}]


def test_authenticate_success_renders_status():
    out = _summarize(_auth_success_trace("premier"))
    assert "authenticate: SUCCESS status=premier" in out


def test_authenticate_failure_renders_failed():
    out = _summarize([{"tool": "authenticate", "result": {"authenticated": False}}])
    assert "authenticate: FAILED" in out


def test_calculator_result_rendered():
    out = _summarize([{"tool": "calculator", "result": {"result": 2000}}])
    assert "calculator: 2000" in out


def test_calculator_error_rendered():
    out = _summarize([{"tool": "calculator", "result": {"error": "bad expression"}}])
    assert "calculator: error" in out


def test_mixed_trace_renders_each_tool_and_keeps_product_formatting():
    trace = [
        {"tool": "filter_products",
         "result": [{"name": "Body Weight Scale", "sale_price": 49.99,
                     "list_price": 59.99, "available": True,
                     "description": "reads kg and lb"}]},
        {"tool": "authenticate",
         "result": {"authenticated": True, "account": {"status": "regular"}}},
        {"tool": "calculator", "result": {"result": 47.49}},
    ]
    out = _summarize(trace)
    assert "authenticate: SUCCESS status=regular" in out
    assert "calculator: 47.49" in out
    # existing product-line formatting must still apply
    assert "Body Weight Scale" in out
    assert "sale=$49.99" in out


# --- Change 3: code-decided auth gate (deterministic, no API) ---

def test_authenticated_true_on_success():
    assert _authenticated(_auth_success_trace()) is True


def test_authenticated_false_on_failure_empty_and_error():
    assert _authenticated([{"tool": "authenticate", "result": {"authenticated": False}}]) is False
    assert _authenticated([]) is False
    assert _authenticated([{"tool": "authenticate", "result": {"error": "tool failed"}}]) is False


def test_system_prompt_drops_rule_when_authenticated():
    prompt = _system_prompt(_auth_success_trace())
    assert _RULE_SENTINEL not in prompt
    assert _RULE_NEEDS_AUTH not in prompt


def test_system_prompt_keeps_rule_when_not_authenticated():
    prompt = _system_prompt([{"tool": "authenticate", "result": {"authenticated": False}}])
    assert _RULE_SENTINEL not in prompt
    assert _RULE_NEEDS_AUTH in prompt
