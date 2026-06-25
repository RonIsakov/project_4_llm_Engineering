"""Tool registry and dispatch.

The registry is a fixed set of five tools. Dispatch validates LLM-provided
arguments with Pydantic and serializes typed results to JSON. The auth gate
(policy 4) is structural: only `authenticate`, which requires the password,
returns account status, and pw/age are absent from every result schema. A tool
that raises returns a JSON error instead of crashing the request.
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any, Callable, Dict, List, Type

from pydantic import BaseModel, ValidationError

from . import authenticate as t_auth
from . import calculator as t_calc
from . import filter_products as t_filter
from . import get_customer as t_get
from . import search_products as t_search


@dataclass
class Tool:
    name: str
    description: str
    args_model: Type[BaseModel]
    run: Callable[[Any, BaseModel], Any]

    def openai_schema(self) -> dict:
        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": self.description,
                "parameters": self.args_model.model_json_schema(),
            },
        }


_MODULES = [t_search, t_filter, t_get, t_auth, t_calc]
REGISTRY: Dict[str, Tool] = {m.NAME: Tool(m.NAME, m.DESCRIPTION, m.ARGS, m.run) for m in _MODULES}
TOOL_SCHEMAS: List[dict] = [t.openai_schema() for t in REGISTRY.values()]


def _to_jsonable(result):
    if isinstance(result, BaseModel):
        return result.model_dump()
    if isinstance(result, list):
        return [_to_jsonable(r) for r in result]
    if isinstance(result, dict):  # recurse so nested models (e.g. {"results": [...]}) serialize
        return {k: _to_jsonable(v) for k, v in result.items()}
    return result


def dispatch(app, name: str, arguments: str) -> str:
    """Validate args, run the tool, and return a JSON string for the LLM."""
    tool = REGISTRY.get(name)
    if tool is None:
        return json.dumps({"error": f"unknown tool: {name}"})
    try:
        args = tool.args_model.model_validate_json(arguments or "{}")
    except ValidationError as e:
        return json.dumps({"error": "invalid arguments", "detail": str(e)})
    try:
        result = tool.run(app, args)
    except Exception as e:  # a tool failure must not crash the request
        return json.dumps({"error": f"tool '{name}' failed: {e}"})
    return json.dumps(_to_jsonable(result), default=str)
