"""Runtime configuration.

Instantiated inside the bootstrap, never at import time. Credentials load from
the environment, or from a local ``.env`` file (see ``.env.example``); every
field stays overridable via the environment.
"""
from __future__ import annotations

from typing import Optional

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        protected_namespaces=(),
    )

    # Azure OpenAI credentials — set via the environment or .env (never committed).
    azure_api_key: str = ""
    azure_base_url: str = ""
    model: str = "gpt-4.1-mini"
    temperature: float = 0.0
    request_timeout: float = 60.0
    max_retries: int = 3

    # Per-query budgets shared across the ReAct loop, reviewer, and revises.
    max_llm_calls: int = 15
    max_tool_calls: int = 15
    max_revise_rounds: int = 2

    # RAG and data files (read from the current working directory).
    rag_top_k: int = 5
    # When search_products filters by a rare attribute (on_sale), it ranks this
    # many candidates then keeps the matching ones. Wider than rag_top_k because
    # a genuine markdown can sit a few ranks down; the agent still judges each
    # kept candidate's fit, so loosely-related hits in the pool are dropped there.
    onsale_search_pool: int = 20
    data_dir: str = "hw4_agent/data"
    product_csv: str = "product_data.csv"

    # Max product records a tool returns to the LLM. Descriptions are sent in
    # full (None = no truncation) so deep feature facts (e.g. a scale's lb/kg
    # readout) are never hidden; prompt size is bounded by the record count, not
    # by clipping content. (The <=3 suggestions cap is enforced on the final
    # answer by the guardrail, not here.)
    max_tool_results: int = 10
    product_desc_chars: Optional[int] = None
