"""Pydantic schemas for the AI assistant endpoint (api/routers/assistant.py).

Wraps ai/'s NL-to-SQL + insight pipeline (Sprint 8) — see ai/README.md for
the pipeline itself. ``result`` is an open ``list[dict]`` rather than a
fixed model because its columns depend entirely on the SQL the LLM
generates for a given question — unlike the fixed-shape reports in
api/schemas/report.py, there's no single schema to declare up front.
"""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class AssistantAskRequest(BaseModel):
    question: str = Field(min_length=1, max_length=500)


class AssistantAskResponse(BaseModel):
    question: str
    sql: str
    result: list[dict[str, Any]]
    insight: str
