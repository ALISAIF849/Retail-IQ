# ai/

**Sprint 8 — AI Assistant (LangChain + Groq)**

Lets a business user ask a question in plain English and get back the SQL that answers it, the query result, and a plain-English insight — grounded in Sprint 2's warehouse schema and Sprint 4's curated business queries, with conversation memory across follow-up questions (within one process — see the HTTP caveat below). Reachable two ways: the REPL in `ai/cli.py`, and `POST /api/v1/assistant/ask` (`api/routers/assistant.py`, added once this module was stable).

## Architecture

```
Question
   │
   ▼
┌───────────────────┐   Introspects the live retailiq schema (views + tables,
│ schema_context.py │   with SQL comments) so SQL generation is grounded in
└─────────┬──────────┘   what actually exists, not what the model assumes.
          │
          ▼
┌───────────────────┐   FAISS + TF-IDF/SVD over Sprint 4's 57 curated
│  retrieval.py      │   business queries — retrieves the most similar
└─────────┬──────────┘   already-correct examples as few-shot context.
          │
          ▼
┌───────────────────┐   LangChain ChatPromptTemplate renders schema +
│  prompts.py         │   examples + question into a system/human message
└─────────┬──────────┘   pair.
          │
          ▼
┌───────────────────┐   The one place that calls the LLM provider directly
│  llm_client.py      │   (Groq SDK) — model, key, error handling.
└─────────┬──────────┘
          │
          ▼
┌───────────────────┐   Rejects anything that isn't a single read-only
│  sql_guard.py       │   SELECT/WITH statement. Never bypassed.
└─────────┬──────────┘
          │
          ▼
┌───────────────────┐   Executes the validated SQL, then asks the LLM to
│ insight_generator   │   turn the result into a plain-English takeaway.
└─────────┬──────────┘
          │
          ▼
┌───────────────────┐   Orchestrates the above + conversation memory —
│  assistant.py        │   the object a future API/CLI talks to.
└────────────────────┘
```

`report_generator.py` reuses the same NL-to-SQL + insight pipeline across several questions to build a multi-section Markdown report; `memory.py` is the conversation-window primitive `assistant.py` and `sql_generator.py` both use for follow-up context.

## Design decisions

### The LLM provider was swapped after shipping — and it only touched one file

This module originally called Anthropic's Claude directly. Once the configured Anthropic account turned out to have no usable API credit, it was switched to Groq (a free-tier-friendly, OpenAI-compatible chat completions API) instead. The entire swap was: rewrite `ai/llm_client.py`'s request/response handling to Groq's shape (a `messages` list with `system`/`user` roles and `response.choices[0].message.content`, instead of Anthropic's separate top-level `system` string and `response.content` blocks), swap one field in `configs/settings.py` (`anthropic_api_key` → `groq_api_key`, plus the default model name), and update `requirements.txt`. **Nothing else changed** — `sql_generator.py`, `insight_generator.py`, `report_generator.py`, and every test in `tests/test_ai_sql_generator.py` / `test_ai_insight_generator.py` / `test_ai_report_generator.py` / `test_ai_assistant.py` depend only on `llm_client.complete(system, user_message) -> str`, never on which provider or SDK sits behind it.

That's the concrete payoff of the "one seam" pattern used throughout this project (`etl/loader.py` owning the one SQLAlchemy engine, `api/database.py` owning the one session factory) — this is the same idea applied to an LLM provider, and it held up under an actual, unplanned provider swap, not just in theory.

### LangChain for prompts and memory primitives, the provider SDK directly for the actual model call

`ai/prompts.py` uses LangChain's `ChatPromptTemplate`, and `ai/memory.py` uses LangChain's `HumanMessage`/`AIMessage` types — both stable, provider-agnostic primitives that needed zero changes across the provider swap above. `ai/llm_client.py` calls the Groq SDK directly rather than going through LangChain's `ChatGroq` wrapper, for the same reason it called Anthropic's SDK directly before: request shapes for LLM providers move (rejected sampling parameters, new required headers, restructured responses) faster than a wrapper package's release cadence, and calling the official SDK directly means every request shape used here is verified against the real, current API rather than inherited from a dependency. LangChain still does real work in this module — it's just not in the one place where provider-shape drift (or a full provider swap, as it turned out) would be most disruptive.

### `sql_guard.py` is a hard boundary, not a suggestion

Every piece of LLM-generated SQL passes through `validate_read_only_sql()` before it ever touches `pd.read_sql()` — no "trusted" bypass exists anywhere in the module. It rejects anything that isn't a single `SELECT`/`WITH` statement and scans for write/DDL keywords (`INSERT`, `UPDATE`, `DELETE`, `DROP`, `CALL`, ...). This is deliberately a small set of strict, cheap checks rather than a full SQL parser — a false rejection just means asking the question differently; a false acceptance means an LLM-authored write against the production warehouse. Comments are stripped before scanning (a keyword sitting inertly inside `-- like this` poses no real risk and shouldn't produce a false rejection), but a keyword anywhere in the executable text — including inside a CTE — is still caught.

### TF-IDF + FAISS for retrieval, not an embeddings API

Business insight generation and NL-to-SQL both benefit from retrieval-augmented generation: showing the model a few of Sprint 4's already-correct business queries as style reference, rather than asking it to invent SQL from the schema alone. Adding a dedicated embeddings API/provider just for retrieval would be one more account, one more dependency, and one more thing to keep in sync with whichever chat-completion provider is configured — unnecessary given the corpus size. A 57-document corpus (Sprint 4's curated queries) is small enough that classical TF-IDF, densified via `TruncatedSVD`, retrieves well — FAISS then does the one thing it's actually for: fast nearest-neighbor search over those dense vectors. No network call, no cost, rebuilt fresh in memory on every process start (the corpus is static and small enough that persistence would add staleness risk for no real benefit), and completely unaffected by the LLM provider swap above.

### Schema introspection over hand-maintained descriptions

`schema_context.py` queries `information_schema`/`pg_catalog` live against the warehouse rather than hard-coding a description of the tables. Sprint 2's DDL (including its table/column `COMMENT ON` statements) is the single source of truth; a hand-written description would drift the moment a future sprint adds a column, and SQL generation would confidently reference something that no longer exists.

### `ai/assistant.py` doesn't know about HTTP or argparse

`RetailIQAssistant.ask()` is the one method `api/routers/assistant.py`, the CLI in `ai/cli.py`, or a test all call — it has no idea which of those is calling it, the same separation `api/services/*.py` keeps from `api/routers/*.py`. That separation is what made wiring in the HTTP endpoint later a small, additive change (one new router + two schemas) rather than a rewrite.

**The HTTP endpoint is stateless; the CLI isn't.** `ai/cli.py`'s REPL keeps one `ConversationMemory` alive for the life of the process, so "what about last quarter?" resolves against what you asked a moment ago. `POST /api/v1/assistant/ask` creates a fresh `RetailIQAssistant` (and empty memory) per request — a serverless HTTP call has no equivalent long-lived process to hang that state off of without a session store, which is a real feature to add later, not something worth faking by, say, smuggling history into every request body.

**Import is lazy, deliberately.** `api/routers/assistant.py` imports `ai.assistant` behind a `try/except ImportError` at module load time. Sprint 9's Docker image never installed `ai/`'s dependencies (groq, langchain-core, faiss-cpu, scikit-learn) or copied `ai/`/`analytics/` into the container — on purpose, to keep that image lean. Rather than revisit that decision, the endpoint degrades to a `501` there instead of crashing the whole app at import time. The Vercel deployment (`docs/VERCEL_DEPLOYMENT.md`) does install those dependencies, so it serves the endpoint fully.

## Real, live-validated results (real LLM calls, real warehouse — nothing stubbed)

Every piece here has been run for real, end-to-end: real schema introspection, real FAISS retrieval over the 57 canned queries, a real Groq call for SQL generation, real `sql_guard` validation, real execution against the warehouse, and a real Groq call for the insight:

- `get_schema_description()` introspected the live schema and correctly picked up 4 views and 9 base tables along with every `COMMENT ON` string from Sprint 2/4's DDL — 11.4 KB of grounded schema text, generated fresh from `pg_catalog`, not hand-typed.
- Asked **"Which product categories generate the most revenue?"** — Groq (`llama-3.3-70b-versatile`) generated `SELECT category, SUM(total_amount) AS revenue FROM vw_sales_detail GROUP BY category ORDER BY revenue DESC`, which passed `sql_guard` and returned real category-revenue data (Electronics $29,371.50 → Beauty $2,236.10), followed by a coherent plain-English insight referencing the actual numbers.
- Asked the follow-up **"What about the lowest one?"** in the same conversation — `ai/memory.py`'s transcript correctly carried the "revenue by category" context forward, and the model generated `... ORDER BY total_revenue ASC LIMIT 1`, correctly identifying Beauty without the category dimension being restated in the second question.
- This is also the live proof behind the "provider swap only touched one file" design-decision note above: none of `sql_generator.py`, `insight_generator.py`, `prompts.py`, or `sql_guard.py` needed a single change to work correctly against Groq instead of the originally-planned Claude.

## Running it

```bash
# Add your key to .env first — see .env.example.
python -m ai.cli
```

```
RetailIQ AI Assistant — ask a business question in plain English.
Type 'exit' or press Ctrl+C to quit.

> Which products generate the most revenue?

SQL:
SELECT product_name, category, SUM(quantity_sold) AS units_sold, SUM(total_amount) AS revenue
FROM vw_sales_detail GROUP BY product_name, category ORDER BY revenue DESC LIMIT 10

Insight:
...
```

Generate a Markdown report from the command line / a script:

```python
from ai.report_generator import ReportGenerator
from etl.loader import get_engine

path = ReportGenerator(get_engine()).generate_and_save()
print(f"Report saved to {path}")
```

## Testing

Every module here is tested without a live LLM call — `ai.llm_client.complete` is monkeypatched at the seam described above, so tests exercise this sprint's own logic (prompting, validation, retrieval, memory windowing, orchestration) rather than the LLM's output, and stay green regardless of which provider is configured. `ai.sql_guard` and `ai.retrieval` need neither a database nor an LLM: the guard is pure regex logic, and retrieval loads the real 57 queries already committed under `analytics/sql/queries/`.

| File | Tests | Needs DB/LLM? |
|---|---|---|
| `tests/test_ai_sql_guard.py` | Read-only validation: accepted/rejected SQL shapes, comment stripping, multi-statement rejection | No |
| `tests/test_ai_retrieval.py` | Corpus loading (all 57 queries), FAISS retrieval relevance and `k` bounds | No |
| `tests/test_ai_memory.py` | Windowed transcript, ordering, bounding, clearing | No |
| `tests/test_ai_prompts.py` | ChatPromptTemplate rendering into (system, human) text | No |
| `tests/test_ai_schema_context.py` | Object/column comment rendering (pure text logic) | No |
| `tests/test_ai_llm_client.py` | Response parsing, content-filter handling, API/connection error wrapping | No (Groq client faked) |
| `tests/test_ai_sql_generator.py` | Code-fence stripping, guard enforcement, memory inclusion, retrieved-example inclusion | No (`complete`/schema faked) |
| `tests/test_ai_insight_generator.py` | Empty-result short-circuit, result formatting/truncation | No (`complete` faked) |
| `tests/test_ai_report_generator.py` | Section composition, partial-failure skipping, file persistence | No (pipeline faked) |
| `tests/test_ai_assistant.py` | End-to-end orchestration, memory updates across turns | No (pipeline faked) |

```bash
pytest tests/test_ai_*.py -q
pytest --cov=ai --cov-report=term-missing
```

## Common mistakes this design avoids

- Letting LLM-generated SQL run against the warehouse with no validation step — one bad generation away from a dropped table.
- Hand-maintaining a schema description that silently drifts from the real DDL.
- Reaching for a second LLM provider just to get text embeddings for retrieval, when the corpus is small enough that classical TF-IDF does the job for free.
- Coupling every LLM call to a fast-moving wrapper package's exact parameter defaults, on a model whose API surface has already moved past some of those assumptions.
- A report generator that aborts entirely because one of several questions failed to generate valid SQL.
- An assistant object that imports FastAPI or argparse, coupling business logic to a specific front-end before either exists.

## Interview questions this sprint prepares you for

1. "How would you stop an LLM-powered SQL agent from ever running a destructive query?" — a hard, non-bypassable validation boundary between generation and execution, not prompt instructions alone.
2. "What's retrieval-augmented generation, and when would you use classical retrieval (TF-IDF) instead of embeddings?" — small, static corpus; no second provider needed; FAISS still doing real nearest-neighbor work over dense (SVD) vectors.
3. "Why introspect a database schema at runtime instead of hard-coding it into a prompt?"
4. "How do you decide which parts of an LLM pipeline to build with a framework (LangChain) versus calling the provider SDK directly?"
5. "How do you test code that calls an LLM, without calling the LLM in your test suite?"
