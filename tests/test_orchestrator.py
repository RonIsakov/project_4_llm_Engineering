"""Tests for the orchestrator control flow (generate -> review -> revise)."""
from types import SimpleNamespace

from hw4_agent.orchestrator import orchestrate
from hw4_agent.schemas.guardrail import ReviewResult


def app(max_llm=15):
    return SimpleNamespace(
        settings=SimpleNamespace(max_llm_calls=max_llm, max_tool_calls=15, max_revise_rounds=2),
        system_prompt="sys",
    )


def make_generate(answers):
    def gen(app, messages, budget):
        budget.spend_llm()
        answer = answers[len(gen.calls)]
        gen.calls.append(answer)
        return answer, []
    gen.calls = []
    return gen


def make_review(verdicts):
    def rev(app, question, answer, trace, budget):
        budget.spend_llm()
        ok = verdicts[len(rev.calls)]
        rev.calls.append(ok)
        return ReviewResult(ok=ok, issues=[] if ok else ["fix"])
    rev.calls = []
    return rev


def test_returns_when_review_ok():
    gen, rev = make_generate(["good answer"]), make_review([True])
    out = orchestrate(app(), "q", generate=gen, review=rev)
    assert out == "good answer"
    assert len(gen.calls) == 1 and len(rev.calls) == 1


def test_revises_until_ok():
    gen, rev = make_generate(["bad", "good"]), make_review([False, True])
    out = orchestrate(app(), "q", generate=gen, review=rev)
    assert out == "good"
    assert len(gen.calls) == 2


def test_stops_after_max_revise_rounds():
    gen, rev = make_generate(["a1", "a2", "a3", "a4"]), make_review([False, False, False, False])
    out = orchestrate(app(), "q", generate=gen, review=rev)
    assert out == "a3"  # initial + 2 revises
    assert len(gen.calls) == 3


def test_budget_exhaustion_returns_best_without_review():
    gen, rev = make_generate(["only"]), make_review([True])
    out = orchestrate(app(max_llm=1), "q", generate=gen, review=rev)
    assert out == "only"
    assert len(rev.calls) == 0


def test_no_match_answer_snapped_to_exact_line():
    drift = "We have no product available today that fits your request."  # trailing period
    gen, rev = make_generate([drift]), make_review([True])
    out = orchestrate(app(), "q", generate=gen, review=rev)
    assert out == "We have no product available today that fits your request"
