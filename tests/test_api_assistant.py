"""Unit tests for api.routers.assistant. RetailIQAssistant.ask is
monkeypatched — no real LLM call, no live warehouse query. The pipeline
itself (NL-to-SQL, sql_guard, insight generation) is already covered by
tests/test_ai_*.py; this file only tests the HTTP wrapper: request/response
shape and exception-to-status-code mapping.
"""

from __future__ import annotations

import pandas as pd
import pytest
from fastapi.testclient import TestClient

from ai.assistant import AssistantAnswer
from ai.exceptions import LLMRequestError, SchemaIntrospectionError, UnsafeSQLError
from api.main import app

API = "/api/v1"


@pytest.fixture
def client():
    with TestClient(app) as test_client:
        yield test_client


def _patch_ask(monkeypatch, side_effect):
    import ai.assistant as assistant_module

    monkeypatch.setattr(assistant_module.RetailIQAssistant, "ask", side_effect)


def test_ask_returns_sql_result_and_insight(client: TestClient, monkeypatch):
    def fake_ask(self, question):
        return AssistantAnswer(
            question=question,
            sql="SELECT 1 AS n",
            result=pd.DataFrame({"n": [1]}),
            insight="There is exactly one row.",
        )

    _patch_ask(monkeypatch, fake_ask)

    response = client.post(f"{API}/assistant/ask", json={"question": "How many rows?"})

    assert response.status_code == 200
    body = response.json()
    assert body["question"] == "How many rows?"
    assert body["sql"] == "SELECT 1 AS n"
    assert body["result"] == [{"n": 1}]
    assert body["insight"] == "There is exactly one row."


def test_ask_rejects_empty_question(client: TestClient):
    response = client.post(f"{API}/assistant/ask", json={"question": ""})
    assert response.status_code == 422


def test_ask_maps_unsafe_sql_error_to_400(client: TestClient, monkeypatch):
    def fake_ask(self, question):
        raise UnsafeSQLError("Generated SQL contains a forbidden keyword: DROP")

    _patch_ask(monkeypatch, fake_ask)

    response = client.post(f"{API}/assistant/ask", json={"question": "drop everything"})
    assert response.status_code == 400


def test_ask_maps_schema_introspection_error_to_503(client: TestClient, monkeypatch):
    def fake_ask(self, question):
        raise SchemaIntrospectionError("Could not introspect the warehouse schema")

    _patch_ask(monkeypatch, fake_ask)

    response = client.post(f"{API}/assistant/ask", json={"question": "anything"})
    assert response.status_code == 503


def test_ask_maps_llm_request_error_to_502(client: TestClient, monkeypatch):
    def fake_ask(self, question):
        raise LLMRequestError("Groq API error")

    _patch_ask(monkeypatch, fake_ask)

    response = client.post(f"{API}/assistant/ask", json={"question": "anything"})
    assert response.status_code == 502
