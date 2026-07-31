"""Unit tests for ai.llm_client. No real network calls — the Groq client
is replaced with fakes that mimic only the shapes llm_client.py actually
reads (``response.choices[0].message.content``,
``response.choices[0].finish_reason``).
"""

import groq
import pytest

import ai.llm_client as llm_client
from ai.exceptions import LLMRequestError
from configs.settings import Settings


class _FakeMessage:
    def __init__(self, content):
        self.content = content


class _FakeChoice:
    def __init__(self, content="ok", finish_reason="stop"):
        self.message = _FakeMessage(content)
        self.finish_reason = finish_reason


class _FakeResponse:
    def __init__(self, content="ok", finish_reason="stop"):
        self.choices = [_FakeChoice(content=content, finish_reason=finish_reason)]


class _FakeCompletions:
    def __init__(self, response=None, exception=None):
        self._response = response
        self._exception = exception

    def create(self, **kwargs):
        if self._exception:
            raise self._exception
        return self._response


class _FakeChat:
    def __init__(self, response=None, exception=None):
        self.completions = _FakeCompletions(response=response, exception=exception)


class _FakeGroqClient:
    def __init__(self, response=None, exception=None):
        self.chat = _FakeChat(response=response, exception=exception)


def _fake_settings_with_key(monkeypatch, **overrides):
    settings = Settings(_env_file=None, groq_api_key="test-key", **overrides)
    monkeypatch.setattr(llm_client, "get_settings", lambda: settings)
    return settings


def test_get_client_raises_when_no_api_key(monkeypatch):
    settings = Settings(_env_file=None)
    monkeypatch.setattr(llm_client, "get_settings", lambda: settings)

    with pytest.raises(LLMRequestError):
        llm_client.get_client()


def test_complete_returns_text_from_response(monkeypatch):
    _fake_settings_with_key(monkeypatch)
    fake_client = _FakeGroqClient(response=_FakeResponse(content="42"))
    monkeypatch.setattr(llm_client, "get_client", lambda: fake_client)

    assert llm_client.complete("system prompt", "question") == "42"


def test_complete_strips_surrounding_whitespace(monkeypatch):
    _fake_settings_with_key(monkeypatch)
    fake_client = _FakeGroqClient(response=_FakeResponse(content="  hello world  \n"))
    monkeypatch.setattr(llm_client, "get_client", lambda: fake_client)

    assert llm_client.complete("system", "question") == "hello world"


def test_complete_raises_on_content_filter(monkeypatch):
    _fake_settings_with_key(monkeypatch)
    fake_client = _FakeGroqClient(
        response=_FakeResponse(content="", finish_reason="content_filter")
    )
    monkeypatch.setattr(llm_client, "get_client", lambda: fake_client)

    with pytest.raises(LLMRequestError):
        llm_client.complete("system prompt", "question")


def test_complete_raises_when_content_is_empty(monkeypatch):
    _fake_settings_with_key(monkeypatch)
    fake_client = _FakeGroqClient(response=_FakeResponse(content=None))
    monkeypatch.setattr(llm_client, "get_client", lambda: fake_client)

    with pytest.raises(LLMRequestError):
        llm_client.complete("system prompt", "question")


def test_complete_wraps_api_status_error(monkeypatch):
    _fake_settings_with_key(monkeypatch)

    class _FakeAPIStatusError(groq.APIStatusError):
        def __init__(self):
            self.status_code = 400
            self.message = "bad request"

    fake_client = _FakeGroqClient(exception=_FakeAPIStatusError())
    monkeypatch.setattr(llm_client, "get_client", lambda: fake_client)

    with pytest.raises(LLMRequestError):
        llm_client.complete("system prompt", "question")


def test_complete_wraps_connection_error(monkeypatch):
    _fake_settings_with_key(monkeypatch)

    class _FakeConnectionError(groq.APIConnectionError):
        def __init__(self):
            pass

    fake_client = _FakeGroqClient(exception=_FakeConnectionError())
    monkeypatch.setattr(llm_client, "get_client", lambda: fake_client)

    with pytest.raises(LLMRequestError):
        llm_client.complete("system prompt", "question")
