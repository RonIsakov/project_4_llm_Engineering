# ARCHITECTURE — HW4 Agentic RAG Agent

_Deep context for the agent's design — records **decisions**, not code summaries._

> This file records the **design** the implementation converged on: the key decisions and
> their rationale, not a line-by-line code summary.

## Goal

A clean, modular, **import-safe** agentic RAG support agent exposing
`answer_question(question: str) -> str`. A raw Azure OpenAI tool-calling **ReAct** loop over 6
tools, wrapped by a two-layer **guardrail** (deterministic + LLM reviewer) that enforces the 7
policies, with **Pydantic v2** validating every boundary and a lazy local **Chroma** RAG index.
Structured for both Part-A correctness (70 pts) and Part-B design credit (30 pts).

The grader does `from hw4 import answer_question` after dropping its **own**
`product_data.csv`, `customers.json`, `customer_store.py`, `policies.txt` into the CWD, then
calls the function once per hidden query. Every decision below serves that contract.

## Tech stack

| Concern        | Choice                                                                 |
|----------------|------------------------------------------------------------------------|
| LLM            | Azure OpenAI via **`openai.OpenAI`** (plain client) pointed at the Azure `/openai/v1/` compat endpoint, model `gpt-4.1-mini` — as the spec's own snippet does (not `AzureOpenAI`; the v1-compat route doesn't need it). |
| Agent loop     | Raw tool-calling **ReAct** loop (LLM picks a tool → we run it → feed result back → repeat), one per-query **`CallBudget`** (15 LLM / 15 tool). |
| RAG            | Local **ChromaDB** + **all-MiniLM-L6-v2** (Chroma's default EF). Doc = `"{Product Name}. {Description}"`. Lazy build on first call; persisted to `data/` keyed by CSV content hash. |
| Validation     | **Pydantic v2** at every boundary: config, LLM→tool args, tool results, customer/product records, guardrail reports, runtime budget. |
| Customer store | `from customer_store import get_cust_data_collection` (grader-provided), wrapped by a thin mongo client. **mongomock**, full pymongo API. |
| Catalog read   | stdlib **`csv`** — no pandas at runtime. |
| Config         | **pydantic-settings** `BaseSettings`; Azure creds read from the environment / a local `.env` (see `.env.example`). |
| Calculator     | **`ast`** whitelist walker — never `eval`/`exec`. |
| Packaging      | Package **`hw4_agent/`** shipped in the zip; `hw4.py` is a 2-line entry shim. |

Spec pins (develop against these exact versions in a clean venv): `openai==1.51.0`,
`httpx==0.27.2`, `chromadb==0.5.5`, `sentence-transformers==3.0.1`, `mongomock==4.1.2`,
`pandas==2.2.2` (dev script only), `kagglehub==0.3.3` (dev only).

## Control flow

`answer_question(question)`:

1. **Lazy bootstrap** (memoized, lock-guarded). First call only: instantiate `Settings`, build
   logger, clients, RAG index (build-or-load by CSV hash), tool registry, load prompts → cached
   `App`. **No heavy work at import time.**
2. **Orchestrator** runs a **Generate → Validate → Revise** loop, all sharing one `CallBudget`:
   - **Generate (ReAct):** system prompt + question → OAI chat w/ tool schemas. On `tool_calls`,
     validate args (Pydantic) → dispatch → append the typed result → repeat until a final answer
     or budget exhaustion. Produces a **candidate** + a structured **trace** (the validated
     records each tool actually returned).
   - **Validate (guardrail):** a **deterministic** Python layer checks the candidate + trace
     (auth gate, ≤3 suggestions, exact no-match line, **provenance** = every price/product in the
     answer is a set-member of the trace's records, discount applied for premier). A hard
     violation **short-circuits** to Revise without spending an LLM call; otherwise an **LLM
     reviewer** audits semantically against the 7 policies.
   - **Revise (≤2 rounds):** feed the critique back into ReAct for a corrected answer. For
     *certain* deterministic failures (e.g. wrong no-match line) **rewrite in code** instead.
3. Return the final string. On budget exhaustion / repeated failure → **return the best candidate
   so far**. `answer_question` never raises.

Not a true parallel watcher (ReAct has no answer to check until it finishes) but a **post-hoc
generate-then-validate** with both a deterministic gate and an LLM critic — rate-friendly and the
strongest Part-B "robustness & discipline" story.

## Policy-enforcement matrix

Mechanical policies are enforced where they're cheap and deterministic; the LLM reviewer is a
*semantic safety net*, never the primary gate for anything the grader matches exactly.

| # | Policy | System prompt | Tool / dispatch | Deterministic guardrail | LLM reviewer |
|---|--------|:---:|:---:|:---:|:---:|
| 1 | Best match | primary (RAG+filters) | RAG ranks | — | secondary |
| 2 | Premier 5% off | instruct | **pricing helper applies discount** | assert applied | catch misses |
| 3 | Premier after $2000/yr | instruct | eligibility via `calculator` | sanity-check math | catch slips |
| 4 | **Auth gate** | instruct strongly | **private fields only on email+pw; `pw`/`age` never in any output; interests ungated for gifts** | **no private field in answer without a matching successful auth in trace** | secondary |
| 5 | CSV authoritative | instruct | tools only read the CSV | **provenance: every fact traces to a tool record** | secondary |
| 6 | ≤3 suggestions | instruct | **tools hard-cap at 3** | backstop count ≤3 | — |
| 7 | Exact no-match line | instruct (verbatim) | tool signals empty result | **primary: emit verbatim line in code** | — |

**Consequence:** policies 4, 6, 7 and the discount math of 2 are guaranteed **by code**, not by
the model's good behavior. The provenance check is feasible *because* tools return
Pydantic-validated records — set-membership, not English parsing.

## Module layout

```
hw4.py                  # 2-line shim: from hw4_agent.entry import answer_question
requirements.txt        # pinned dependency versions

hw4_agent/
  __init__.py           # EMPTY — no heavy imports (guards import-safety)
  entry.py              # answer_question + memoized lock-guarded bootstrap (stdlib-only top level)
  orchestrator.py       # generate→validate→revise loop; owns the shared CallBudget
  agent.py              # raw OAI tool-calling ReAct loop
  config.py             # pydantic-settings Settings (Azure creds from env/.env); instantiated in bootstrap
  errors.py             # content-filter (BadRequestError) / rate-limit / tool-error handling
  logger.py             # NullHandler at import; configured in bootstrap
  clients/  oai_client.py  mongo_client.py            # function-local heavy imports
  tools/    base.py (registry + dispatch enforces 4/6/7) + one file per tool:
            search_products  filter_products  get_customer  authenticate  read_policies  calculator
  schemas/  customer.py  product.py  tool_io.py  messages.py  guardrail.py  runtime.py (CallBudget)
  rag/      catalog.py (stdlib-csv load + filter)   index.py (lazy Chroma build/persist by hash)
  guardrails/ deterministic.py   reviewer.py (LLM)   runner.py (combine + bounded revise)
  prompts/  react_system.txt (7 policies + tool guidance)   reviewer.txt
  data/                 # persisted Chroma index keyed by CSV hash (content gitignored)

scripts/  (DEV ONLY, not shipped)  ingest.py  smoke.py
tests/    (DEV ONLY)  test_import_safety.py + filter / calculator / guardrail tests
```

`prompts.md` (Part B) is assembled from the canonical `prompts/*.txt` + tool `description`
strings so they never drift.

## Key decisions

1. **Package + shim**, name `hw4_agent` — unique, can't collide with grader files
   (`customer_store`, `product_data`, `customers`, `policies`) or bare-name CWD modules. No
   `sys.path` hacks (CWD is already `sys.path[0]`). Internal imports are explicit-relative.
   _Why:_ the spec's "just hw4.py" wording only forbids re-shipping the **gist** files; a package
   in the zip is allowed and far better for Part-B design quality.
2. **Import-safety is the dominant constraint.** `sentence-transformers` (~18 s, pulls torch),
   `chromadb`, `openai`, and `from customer_store import …` are **all deferred** into the lazy
   bootstrap / function-local sites. `__init__.py` is empty; `Settings()` is instantiated in the
   bootstrap, never at class-definition time. Enforced by a `sys.modules` assertion test.
   _Why:_ `from hw4 import answer_question` must be instant and side-effect-free, and the grader's
   data files may not be present at import time.
3. **Single shared `CallBudget`** across ReAct + reviewer + all revise rounds (not per-round).
   _Why:_ makes the 15-call cap real, makes infinite loops structurally impossible, and bounds
   rate-limit usage; exhaustion returns the best candidate instead of raising.
4. **Two-layer guardrail** (deterministic short-circuit → LLM reviewer) with **provenance** via
   validated tool records. Hard/exact policies (4, 6, 7, discount of 2) enforced at the tool +
   deterministic layers; reviewer is semantic only. _Why:_ LLMs paraphrase — never let the model
   be the primary gate for a string the grader matches exactly or for the auth gate.
5. **RAG**: lazy Chroma, in-memory memo for the grade-time path (import-once / call-many), **plus**
   hash-keyed disk persistence in `data/` as a dev accelerator. _Why:_ correct for the grader's
   own CSV (rebuild on content change), fast on repeat dev runs; content-hash keying makes a stale
   index impossible.
6. **No pandas at runtime** (stdlib `csv`); pandas stays a dev-only dep for the unshipped
   `fetch_product_data.py`. _Why:_ 787 rows don't need pandas, and it drops a ~0.5 s import + a
   runtime dependency.
7. **Determinism**: `temperature=0`, client `timeout`/`max_retries` set. _Why:_ stable behavior
   across the grader's "different but similar" queries.

## Top risks → mitigations

1. **Version drift** — current `.venv` has newer majors than the spec pins, whose OAI
   tool-calling and Chroma EF APIs differ → develop in a clean venv from the pinned
   `requirements.txt`; run the full smoke suite against the pins before submitting.
2. **Import-safety regression** via a transitive top-level heavy import → `sys.modules` assertion
   test, re-run after every module and in the extracted-zip dir.
3. **Exact-string / auth policies left to the LLM** → enforce 4/6/7 in code; emit the policy-7
   line verbatim from code; `pw`/`age` never in any output schema.
4. **Revise-loop rate blowup** → one shared `CallBudget`; deterministic short-circuit before the
   reviewer; best-candidate on exhaustion.
5. **Hardcoding to samples / shipping gist files** → read CSV/policies from CWD, customers via
   import; ship none of the gist files; drive everything off RAG + filters + policy text; test in
   a clean dir with substituted data.

## As-built deviations (supersede the above where they conflict)

Decisions made during implementation that differ from the design recorded earlier in this file:

1. **Tool set is 5, not 6** — dropped `read_policies`. The 7 policies live in the system prompt
   and the reviewer, so reading `policies.txt` at runtime was redundant.
2. **Stateless tools; auth gate is structural** — `authenticate` is the *only* tool that returns
   account status (and it requires `pw`); `get_customer` returns non-sensitive name + interests
   only. No `SessionState`, so private data is unreachable without the password.
3. **Guardrail simplified to LLM-reviewer-only + bounded revise** — the deterministic layer was
   dropped (fragile provenance/≤3 heuristics with false-positive risk; the auth gate is already
   structural). No-match exactness comes from a small orchestrator "snap"; on failure the agent
   returns a neutral fallback message, never the no-match line.
4. **RAG specifics** — explicit `SentenceTransformerEmbeddingFunction("all-MiniLM-L6-v2")` (not
   Chroma's implicit default), atomic rebuild on partial-build failure, telemetry disabled; the
   embedded document is `"Name: {name}. Description: {desc} Brand: {brand}. Category: {cat}."`
5. **Reviewer + description grounding** — descriptions are sent to the agent and reviewer in
   **full** (`product_desc_chars=None`); any fixed cap risked hiding feature facts that sit deep in
   a description (measured: a 1500 cap still truncates ~30% of products), and prompt size is bounded
   by `max_tool_results`, not by clipping content. The 162-char boilerplate disclaimer is stripped
   at parse (`schemas/product.py:_strip_disclaimer`) so it pollutes neither embeddings nor the LLM
   view. The reviewer sees the **same full name + description** the agent saw (no `name[:70]` clip).
   A claimed feature must be grounded in the product **name or description**; for a **required**
   feature, an item whose facts don't show it does not qualify.
6. **Symmetric exclusive price bounds** — `filter_products` takes `max_price_exclusive` /
   `min_price_exclusive` (strict `<` / `>`) beside the inclusive `max_price` / `min_price`, so the
   LLM expresses "less than"/"under" vs "at most"/"up to" structurally instead of fudging the value;
   the catalog filter enforces it and the reviewer backstops a boundary-equal price. System-prompt
   examples are kept **generic** (no eval-query phrasings) to avoid overfitting (see the
   `prompt-no-eval-examples` memory).
