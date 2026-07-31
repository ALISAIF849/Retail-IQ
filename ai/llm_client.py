"""The one place in ai/ that calls out to the LLM provider (Groq).

Every other module in this package (sql_generator, insight_generator,
report_generator) goes through ``complete()`` rather than importing
``groq`` directly — the same "one seam" discipline as etl/loader.py owning
the only SQLAlchemy engine, or api/database.py owning the only ORM session
factory. It means a provider swap, a retry policy, or a logging change
happens in exactly one file — which is exactly what happened here: this
module originally called Anthropic's Messages API directly; when the
configured Anthropic account had no usable credit, it was swapped to Groq
without touching sql_generator.py, insight_generator.py, report_generator.py,
prompts.py, or a single test in tests/test_ai_sql_generator.py /
test_ai_insight_generator.py / test_ai_report_generator.py — all of them
depend on this module's ``complete(system, user_message) -> str`` contract,
never on how it's implemented.

Groq's API is OpenAI-compatible chat completions (a `messages` list with
`system`/`user`/`assistant` roles), not Anthropic's Messages API (a
separate top-level `system` string) — the request shape below reflects
that, not Anthropic's.
"""

from __future__ import annotations

import logging

import groq

from ai.exceptions import LLMRequestError
from configs.settings import get_settings

logger = logging.getLogger(__name__)


def get_client() -> groq.Groq:
    """Build a Groq client from configured settings.

    Raises immediately (rather than deferring to the first failed request)
    if no API key is configured — a missing key should be an obvious
    startup-time error, not a confusing 401 three call-frames deep.
    """
    settings = get_settings()
    if settings.groq_api_key is None:
        raise LLMRequestError(
            "GROQ_API_KEY is not set. Add it to your .env file — see .env.example."
        )
    return groq.Groq(api_key=settings.groq_api_key.get_secret_value())


def complete(system: str, user_message: str, *, max_tokens: int | None = None) -> str:
    """Send one request to the LLM and return its text response.

    Deliberately a single-shot request/response, not a streaming call —
    every caller in this module needs the complete text before it can do
    anything useful with it (validate SQL, format an insight), so streaming
    would only add complexity with no user-facing benefit at this size of
    request.
    """
    settings = get_settings()
    client = get_client()

    try:
        response = client.chat.completions.create(
            model=settings.ai_model,
            max_tokens=max_tokens or settings.ai_max_tokens,
            messages=[
                {"role": "system", "content": system},
                {"role": "user", "content": user_message},
            ],
        )
    except groq.APIStatusError as exc:
        logger.error("Groq API error (status=%s): %s", exc.status_code, exc.message)
        raise LLMRequestError(f"LLM request failed: {exc.message}") from exc
    except groq.APIConnectionError as exc:
        logger.error("Groq connection error: %s", exc)
        raise LLMRequestError("Could not reach the LLM provider — check network access.") from exc

    choice = response.choices[0]
    if choice.finish_reason == "content_filter":
        logger.warning("LLM refused the request (model=%s)", settings.ai_model)
        raise LLMRequestError("The model declined to answer this request.")

    content = choice.message.content
    if not content:
        raise LLMRequestError("LLM response contained no text content.")
    return content.strip()
