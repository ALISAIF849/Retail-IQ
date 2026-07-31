"""Unit tests for ai.llm_client. No real network calls — the Anthropic
client is replaced with fakes that mimic only the shapes llm_client.py
actually reads (``response.content``, ``response.stop_reason``).
"""

import anthropic
import pytest

import ai.llm_client as llm_client
from ai.exceptions import LLMRequestError
from configs.settings import Settings


class _FakeTextBlock:
    def __init__(self, text):
        self.type = "text"
        self.text = text


class _FakeResponse:
    def __init__(self, text="ok", stop_reason="end_turn"):
        self.content = [_FakeTextBlock(text)]
        self.stop_reason = stop_reason


class _FakeMessages:
    def __init__(self, response=None, exception=None):
        self._response = response
        self._exception = exception

    def create(self, **kwargs):
        if self._exception:
            raise self._exception
        return self._response


class _FakeAnthropicClient:
    def __init__(self, response=None, exception=None):
        self.messages = _FakeMessages(response=response, exception=exception)


def _fake_settings_with_key(monkeypatch, **overrides):
    settings = Settings(_env_file=None, anthropic_api_key="test-key", **overrides)
    monkeypatch.setattr(llm_client, "get_settings", lambda: settings)
    return settings


def test_get_client_raises_when_no_api_key(monkeypatch):
    settings = Settings(_env_file=None)
    monkeypatch.setattr(llm_client, "get_settings", lambda: settings)

    with pytest.raises(LLMRequestError):
        llm_client.get_client()


def test_complete_returns_text_from_response(monkeypatch):
    _fake_settings_with_key(monkeypatch)
    fake_client = _FakeAnthropicClient(response=_FakeResponse(text="42"))
    monkeypatch.setattr(llm_client, "get_client", lambda: fake_client)

    assert llm_client.complete("system prompt", "question") == "42"


def test_complete_concatenates_multiple_text_blocks(monkeypatch):
    _fake_settings_with_key(monkeypatch)
    response = _FakeResponse(text="ignored")
    response.content = [_FakeTextBlock("hello "), _FakeTextBlock("world")]
    fake_client = _FakeAnthropicClient(response=response)
    monkeypatch.setattr(llm_client, "get_client", lambda: fake_client)

    assert llm_client.complete("system", "question") == "hello world"


def test_complete_raises_on_refusal(monkeypatch):
    _fake_settings_with_key(monkeypatch)
    fake_client = _FakeAnthropicClient(response=_FakeResponse(text="", stop_reason="refusal"))
    monkeypatch.setattr(llm_client, "get_client", lambda: fake_client)

    with pytest.raises(LLMRequestError):
        llm_client.complete("system prompt", "question")


def test_complete_wraps_api_status_error(monkeypatch):
    _fake_settings_with_key(monkeypatch)

    class _FakeAPIStatusError(anthropic.APIStatusError):
        def __init__(self):
            self.status_code = 400
            self.message = "bad request"

    fake_client = _FakeAnthropicClient(exception=_FakeAPIStatusError())
    monkeypatch.setattr(llm_client, "get_client", lambda: fake_client)

    with pytest.raises(LLMRequestError):
        llm_client.complete("system prompt", "question")


def test_complete_wraps_connection_error(monkeypatch):
    _fake_settings_with_key(monkeypatch)

    class _FakeConnectionError(anthropic.APIConnectionError):
        def __init__(self):
            pass

    fake_client = _FakeAnthropicClient(exception=_FakeConnectionError())
    monkeypatch.setattr(llm_client, "get_client", lambda: fake_client)

    with pytest.raises(LLMRequestError):
        llm_client.complete("system prompt", "question")
