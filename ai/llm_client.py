"""The one place in ai/ that calls out to Claude.

Every other module in this package (sql_generator, insight_generator,
report_generator) goes through ``complete()`` rather than importing
``anthropic`` directly — the same "one seam" discipline as etl/loader.py
owning the only SQLAlchemy engine, or api/database.py owning the only ORM
session factory. It means a provider swap, a retry policy, or a logging
change happens in exactly one file.

Design note — why LangChain only supplies prompt templates here (ai/prompts.py,
ai/memory.py) and not the model call itself: LangChain's ``ChatAnthropic``
wrapper trails the raw API by however long its own release cycle takes, and
this project targets a model (``claude-opus-5``) whose request shape has
already moved past older assumptions the wrapper may still encode (e.g.
sampling parameters that are rejected outright on current models — see the
Anthropic API migration notes). Calling the official ``anthropic`` SDK
directly means every request shape used here is verified against the current
API rather than inherited from a dependency's defaults.
"""

from __future__ import annotations

import logging

import anthropic

from ai.exceptions import LLMRequestError
from configs.settings import get_settings

logger = logging.getLogger(__name__)


def get_client() -> anthropic.Anthropic:
    """Build an Anthropic client from configured settings.

    Raises immediately (rather than deferring to the first failed request)
    if no API key is configured — a missing key should be an obvious
    startup-time error, not a confusing 401 three call-frames deep.
    """
    settings = get_settings()
    if settings.anthropic_api_key is None:
        raise LLMRequestError(
            "ANTHROPIC_API_KEY is not set. Add it to your .env file — " "see .env.example."
        )
    return anthropic.Anthropic(api_key=settings.anthropic_api_key.get_secret_value())


def complete(system: str, user_message: str, *, max_tokens: int | None = None) -> str:
    """Send one request to Claude and return its text response.

    Deliberately a single-shot request/response, not a streaming call —
    every caller in this module needs the complete text before it can do
    anything useful with it (validate SQL, format an insight), so streaming
    would only add complexity with no user-facing benefit at this size of
    request.
    """
    settings = get_settings()
    client = get_client()

    try:
        response = client.messages.create(
            model=settings.ai_model,
            max_tokens=max_tokens or settings.ai_max_tokens,
            system=system,
            messages=[{"role": "user", "content": user_message}],
        )
    except anthropic.APIStatusError as exc:
        logger.error("Anthropic API error (status=%s): %s", exc.status_code, exc.message)
        raise LLMRequestError(f"LLM request failed: {exc.message}") from exc
    except anthropic.APIConnectionError as exc:
        logger.error("Anthropic connection error: %s", exc)
        raise LLMRequestError("Could not reach the LLM provider — check network access.") from exc

    if response.stop_reason == "refusal":
        logger.warning("LLM refused the request (model=%s)", settings.ai_model)
        raise LLMRequestError("The model declined to answer this request.")

    text_blocks = [block.text for block in response.content if block.type == "text"]
    if not text_blocks:
        raise LLMRequestError("LLM response contained no text content.")
    return "".join(text_blocks).strip()
