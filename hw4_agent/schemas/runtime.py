"""Per-request call budget shared by the agent and guardrails."""
from __future__ import annotations

from dataclasses import dataclass


@dataclass
class CallBudget:
    max_llm: int
    max_tool: int
    llm_used: int = 0
    tool_used: int = 0

    def can_llm(self) -> bool:
        return self.llm_used < self.max_llm

    def can_tool(self) -> bool:
        return self.tool_used < self.max_tool

    def spend_llm(self) -> None:
        self.llm_used += 1

    def spend_tool(self) -> None:
        self.tool_used += 1
