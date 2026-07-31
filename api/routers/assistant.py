"""AI assistant endpoint: a plain-English question in, generated SQL +
result + insight out. Wraps ai/'s NL-to-SQL pipeline (Sprint 8) over HTTP —
see ai/README.md for the pipeline itself (schema introspection, FAISS
retrieval, sql_guard validation) and this docstring for what's specific to
the HTTP wrapper.

ai/ (and its dependencies — groq, langchain-core, faiss-cpu, scikit-learn)
is intentionally NOT part of the lean Docker image built in Sprint 9
(docker/api/Dockerfile only copies api/, configs/, etl/ and installs from
docker/api/requirements.txt). Importing ai/ lazily here, behind a try/except
at module load time, means that image keeps working completely unchanged —
this endpoint degrades to a clear 501 instead of crashing the whole app at
import time — while a deployment that does have ai/'s dependencies
installed (Vercel; see docs/VERCEL_DEPLOYMENT.md) serves it fully.
"""

from __future__ import annotations

import logging

from fastapi import APIRouter, HTTPException, status

from api.database import engine
from api.schemas.assistant import AssistantAskRequest, AssistantAskResponse

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/assistant", tags=["AI Assistant"])

try:
    from ai.assistant import RetailIQAssistant
    from ai.exceptions import LLMRequestError, SchemaIntrospectionError, UnsafeSQLError

    _AI_IMPORT_ERROR: Exception | None = None
except ImportError as exc:  # pragma: no cover - exercised only when ai/'s deps are absent
    _AI_IMPORT_ERROR = exc


@router.post("/ask", response_model=AssistantAskResponse)
def ask(payload: AssistantAskRequest) -> dict:
    """Stateless by design: a fresh ``RetailIQAssistant`` (and empty
    conversation memory) is created per request. ``ai/cli.py``'s REPL keeps
    memory across turns within one long-lived process; an HTTP endpoint has
    no equivalent "one process, many turns" lifetime to hang that state off
    of without a session store — a real feature to add later, not
    something worth faking here.
    """
    if _AI_IMPORT_ERROR is not None:
        raise HTTPException(
            status_code=status.HTTP_501_NOT_IMPLEMENTED,
            detail="The AI assistant isn't available in this deployment.",
        )

    assistant = RetailIQAssistant(engine)
    try:
        answer = assistant.ask(payload.question)
    except UnsafeSQLError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    except SchemaIntrospectionError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc)
        ) from exc
    except LLMRequestError as exc:
        logger.error("AI assistant LLM request failed: %s", exc)
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc)) from exc

    return {
        "question": answer.question,
        "sql": answer.sql,
        "result": answer.result.to_dict(orient="records"),
        "insight": answer.insight,
    }
