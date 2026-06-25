# Agentic RAG Customer-Support Agent

> A grounded, import-safe customer-support agent: a ReAct tool-calling loop over a product
> catalog and customer store, wrapped by an LLM reviewer that enforces a set of business policies.

## Overview

The agent answers free-text customer-support questions through a single entry point,
`answer_question(question: str) -> str`. It runs a raw **ReAct** tool-calling loop (the model
picks a tool, the tool runs, its validated result is fed back, repeat) over five tools, then a
**generate → validate → revise** loop has an LLM **reviewer** audit the candidate answer against
the support policies and, when needed, send it back for a bounded revision. Every product fact in
the answer is grounded in the catalog — never the model's own knowledge.

Key design constraints:

- **Import-safe** — `from hw4 import answer_question` does no heavy work and has no side effects;
  the model, embeddings, RAG index, and data files all load lazily on the first call.
- **Grounded** — product facts come only from `product_data.csv`; the no-match case is explicit.
- **Auth-gated** — a customer's private account data is reachable only with a matching email **and**
  password; the gate is structural (only the `authenticate` tool returns account status).
- **Safe math** — the calculator evaluates an `ast` whitelist, never `eval`/`exec`.

## Features

- **ReAct agent loop** over five tools: `search_products` (semantic RAG), `filter_products`
  (exact attribute/price filters), `get_customer`, `authenticate`, and `calculator`.
- **LLM reviewer + bounded revise** — a single shared call budget spans the agent loop, the
  reviewer, and all revise rounds, so loops are structurally bounded; on exhaustion the best
  candidate so far is returned. `answer_question` never raises.
- **Local RAG** — ChromaDB + `all-MiniLM-L6-v2`, built lazily on first call and persisted to disk
  keyed by the catalog's content hash (rebuilds automatically when the CSV changes).
- **Pydantic v2 everywhere** — config, model→tool arguments, tool results, and customer/product
  records are validated at every boundary.

## Tech Stack

- **Python** 3.10+
- **OpenAI SDK** (`openai`) pointed at an Azure OpenAI `/openai/v1/`-compatible endpoint — model
  `gpt-4.1-mini`
- **ChromaDB** + **sentence-transformers** (`all-MiniLM-L6-v2`) — local vector search
- **Pydantic** + **pydantic-settings** — validation and configuration
- **mongomock** — in-memory, pymongo-compatible customer store

## Project Structure

```
hw4.py                     # import-safe entry shim: exposes answer_question
query.py                   # terminal interface: interactive REPL + one-shot query mode
hw4_agent/
  entry.py                 # answer_question + memoized, lock-guarded lazy bootstrap
  orchestrator.py          # generate -> validate -> revise loop; owns the shared call budget
  agent.py                 # raw OpenAI tool-calling ReAct loop
  config.py                # pydantic-settings Settings (Azure creds from env/.env)
  logger.py                # NullHandler at import; configured in the bootstrap
  clients/                 # oai_client.py, mongo_client.py (heavy imports kept function-local)
  tools/                   # base.py + the five tools: search_products, filter_products,
                           #   get_customer, authenticate, calculator
  rag/                     # catalog.py (stdlib-csv load + filter), index.py (lazy Chroma build)
  guardrails/              # reviewer.py (LLM policy reviewer)
  schemas/                 # Pydantic models: customer, product, tool I/O, runtime, guardrail
  prompts/                 # react_system.txt, reviewer.txt
  data/                    # persisted Chroma index, built lazily on first call (gitignored)
docs/ARCHITECTURE.md       # design decisions and rationale
tests/                     # pytest suite
scripts/smoke.py           # quick local smoke runner
example_queries.txt        # sample questions (read by scripts/smoke.py)
```

See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) for the design rationale.

## Installation

```bash
pip install -r requirements.txt
cp .env.example .env        # then fill in your Azure OpenAI key + endpoint
```

Configuration is read from the environment (or the local `.env`): `AZURE_API_KEY`,
`AZURE_BASE_URL`, and `MODEL`. The `.env` file is gitignored — never commit real credentials.

## Runtime data

The agent reads its data from the **current working directory** at run time; these files are
**not** part of this repository and must be supplied where you run it:

- `product_data.csv` — the product catalog (the only source of product facts).
- `customer_store.py` — exposes `get_cust_data_collection()` for the customer store.
- `customers.json` — the customer records that `customer_store.py` loads.

(`policies.txt` may also be present but is not read at run time — the support policies live in the
prompts, so the agent does not load the file.)

## Usage

### Terminal interface

`query.py` is a thin terminal wrapper around `answer_question`:

```bash
# Interactive REPL — type a question, press Enter, get an answer.
# Exit with 'exit', 'quit', or Ctrl-D / Ctrl-C.
python query.py

# One-shot — pass the question as arguments for a single answer.
python query.py "Do you have a budget wireless keyboard?"
```

### Python API

```python
from hw4 import answer_question

print(answer_question("Do you have a budget wireless keyboard?"))
```

## Testing

```bash
python -m pytest tests/
```

Tests that exercise the live Azure endpoint require a configured `.env`; the rest run offline.