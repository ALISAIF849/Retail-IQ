# ai/

**Sprint 8 — AI Assistant (LangChain + Claude)**

Lets a business user ask a question in plain English and get back the SQL that answers it, the query result, and a plain-English insight — grounded in Sprint 2's warehouse schema and Sprint 4's curated business queries, with conversation memory across follow-up questions. No integration into `api/` yet — this sprint is the assistant module itself, not a new HTTP surface.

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
┌───────────────────┐   The one place that calls Claude directly
│  llm_client.py      │   (anthropic SDK) — model, key, error handling.
└─────────┬──────────┘
          │
          ▼
┌───────────────────┐   Rejects anything that isn't a single read-only
│  sql_guard.py       │   SELECT/WITH statement. Never bypassed.
└─────────┬──────────┘
          │
          ▼
┌───────────────────┐   Executes the validated SQL, then asks Claude to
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

### LangChain for prompts and memory primitives, the official `anthropic` SDK for the actual model call

This is the one design decision worth calling out explicitly, the same way `api/README.md` explains why the API uses the ORM while `etl/` uses Core. `ai/prompts.py` uses LangChain's `ChatPromptTemplate`, and `ai/memory.py` uses LangChain's `HumanMessage`/`AIMessage` types — both stable, minimal primitives. But `ai/llm_client.py` calls `anthropic.Anthropic().messages.create(...)` directly rather than going through LangChain's `ChatAnthropic` wrapper.

Why: `claude-opus-5` (this project's configured model) has already moved past request-shape assumptions a wrapper package might still encode — for example, sampling parameters (`temperature`/`top_p`) that current-generation Claude models reject outright. Calling the official SDK directly means every request shape used here is verified against the current API, not inherited from a dependency's release cadence. LangChain still does real work in this module (prompt templating, message types for memory) — it's just not in the one place where API-shape drift would be most damaging.

### `sql_guard.py` is a hard boundary, not a suggestion

Every piece of LLM-generated SQL passes through `validate_read_only_sql()` before it ever touches `pd.read_sql()` — no "trusted" bypass exists anywhere in the module. It rejects anything that isn't a single `SELECT`/`WITH` statement and scans for write/DDL keywords (`INSERT`, `UPDATE`, `DELETE`, `DROP`, `CALL`, ...). This is deliberately a small set of strict, cheap checks rather than a full SQL parser — a false rejection just means asking the question differently; a false acceptance means an LLM-authored write against the production warehouse. Comments are stripped before scanning (a keyword sitting inertly inside `-- like this` poses no real risk and shouldn't produce a false rejection), but a keyword anywhere in the executable text — including inside a CTE — is still caught.

### TF-IDF + FAISS for retrieval, not an embeddings API

Business insight generation and NL-to-SQL both benefit from retrieval-augmented generation: showing the model a few of Sprint 4's already-correct business queries as style reference, rather than asking it to invent SQL from the schema alone. Anthropic doesn't expose a text-embedding endpoint, and adding a second LLM provider just for embeddings would undercut the whole point of standardizing on one provider. A 57-document corpus (Sprint 4's curated queries) is small enough that classical TF-IDF, densified via `TruncatedSVD`, retrieves well — FAISS then does the one thing it's actually for: fast nearest-neighbor search over those dense vectors. No network call, no cost, rebuilt fresh in memory on every process start (the corpus is static and small enough that persistence would add staleness risk for no real benefit).

### Schema introspection over hand-maintained descriptions

`schema_context.py` queries `information_schema`/`pg_catalog` live against the warehouse rather than hard-coding a description of the tables. Sprint 2's DDL (including its table/column `COMMENT ON` statements) is the single source of truth; a hand-written description would drift the moment a future sprint adds a column, and SQL generation would confidently reference something that no longer exists.

### `ai/assistant.py` doesn't know about HTTP or argparse

`RetailIQAssistant.ask()` is the one method a future API router, the CLI in `ai/cli.py`, or a test all call — it has no idea which of those is calling it, the same separation `api/services/*.py` keeps from `api/routers/*.py`. Wiring this into `api/` as an actual endpoint is future work, not this sprint's scope.

## Real, live-validated results from this sprint

Every DB-touching piece here was run against the actual `retailiq` warehouse this sprint's earlier work built (not mocked):

- `get_schema_description()` introspected the live schema and correctly picked up 4 views and 9 base tables along with every `COMMENT ON` string from Sprint 2/4's DDL (e.g. `vw_daily_sales_summary: One row per day: orders, units, revenue...`) — 11.4 KB of grounded schema text, generated fresh from `pg_catalog`, not hand-typed.
- The full pipeline — real schema introspection, real FAISS retrieval over the 57 canned queries, real prompt rendering, real `sql_guard` validation, real execution — was run end-to-end against the warehouse with only the LLM call itself stubbed (no API key was available in this environment; the user will supply their own). A generated-shaped query (`SELECT store_name, region, SUM(total_amount) AS revenue FROM vw_sales_detail GROUP BY store_name, region ORDER BY revenue DESC`) passed validation and returned real revenue-by-store data from the warehouse:

  ```
                      store_name region   revenue
  0      RetailIQ Standard Delhi  North  19814.68
  1  RetailIQ Standard Bengaluru  South  17761.84
  2         RetailIQ Outlet Pune   West  15446.32
  ```

**What's not yet live-validated:** an actual call to Claude. This module was built and tested against a real database with the LLM call point stubbed, because no `ANTHROPIC_API_KEY` was available in this environment — see "Running it" below for what to do once you add your own key.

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

Every module here is tested without a live LLM call — `ai.llm_client.complete` is monkeypatched at the seam described above, so tests exercise this sprint's own logic (prompting, validation, retrieval, memory windowing, orchestration) rather than Claude's output. `ai.sql_guard` and `ai.retrieval` need neither a database nor an LLM: the guard is pure regex logic, and retrieval loads the real 57 queries already committed under `analytics/sql/queries/`.

| File | Tests | Needs DB/LLM? |
|---|---|---|
| `tests/test_ai_sql_guard.py` | Read-only validation: accepted/rejected SQL shapes, comment stripping, multi-statement rejection | No |
| `tests/test_ai_retrieval.py` | Corpus loading (all 57 queries), FAISS retrieval relevance and `k` bounds | No |
| `tests/test_ai_memory.py` | Windowed transcript, ordering, bounding, clearing | No |
| `tests/test_ai_prompts.py` | ChatPromptTemplate rendering into (system, human) text | No |
| `tests/test_ai_schema_context.py` | Object/column comment rendering (pure text logic) | No |
| `tests/test_ai_llm_client.py` | Response parsing, refusal handling, API/connection error wrapping | No (Anthropic client faked) |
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
