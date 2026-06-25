"""Raw OpenAI tool-calling ReAct loop."""
from __future__ import annotations

import json
from typing import List, Tuple

import openai

from .logger import get_logger
from .tools.base import TOOL_SCHEMAS, dispatch

_log = get_logger()


def _assistant_message(msg) -> dict:
    out = {"role": "assistant", "content": msg.content or ""}
    if msg.tool_calls:
        out["tool_calls"] = [
            {
                "id": tc.id,
                "type": "function",
                "function": {"name": tc.function.name, "arguments": tc.function.arguments},
            }
            for tc in msg.tool_calls
        ]
    return out


def _complete(app, messages):
    return app.oai.chat.completions.create(
        model=app.settings.model,
        messages=messages,
        tools=TOOL_SCHEMAS,
        tool_choice="auto",
        temperature=app.settings.temperature,
    )


def run_react(app, messages: List[dict], budget) -> Tuple[str, list]:
    """Run the tool-calling loop until a final answer or budget exhaustion.

    Mutates messages in place and returns (answer_text, trace), where trace
    lists each tool's parsed result for the guardrail to inspect.
    """
    trace: list = []
    answer = ""
    while budget.can_llm():
        budget.spend_llm()
        try:
            msg = _complete(app, messages).choices[0].message
        except openai.BadRequestError as e:
            # Content filter rejected the request (not auto-retried by the SDK).
            # Surface the block as a turn the model can react to and rephrase,
            # bounded by the shared call budget.
            _log.warning("completion rejected by content filter: %s", e)
            messages.append({
                "role": "user",
                "content": (
                    "Your previous attempt was blocked by the content filter. "
                    "Rephrase your response to avoid any problematic content and continue."
                ),
            })
            continue
        messages.append(_assistant_message(msg))
        answer = msg.content or answer
        if not msg.tool_calls:
            break
        for tc in msg.tool_calls:
            _log.info("-> %s %s", tc.function.name, tc.function.arguments)
            if budget.can_tool():
                budget.spend_tool()
                result = dispatch(app, tc.function.name, tc.function.arguments)
            else:
                result = json.dumps({"error": "tool budget exhausted; answer with what you have"})
            _log.info("   <- %s", result[:300])
            messages.append({"role": "tool", "tool_call_id": tc.id, "content": result})
            trace.append({"tool": tc.function.name, "result": json.loads(result)})
    return answer, trace
