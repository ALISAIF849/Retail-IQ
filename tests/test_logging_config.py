"""Unit tests for configs.logging_config.

Covers: setup_logging attaches exactly one console + one file handler, is
idempotent across repeated calls (no duplicate handlers), and honors the
configured log level.
"""

import logging

import pytest

import configs.logging_config as logging_config
from configs.logging_config import setup_logging
from configs.settings import Settings


@pytest.fixture(autouse=True)
def _reset_root_logger():
    root = logging.getLogger()
    original_handlers = list(root.handlers)
    original_level = root.level
    for handler in original_handlers:
        root.removeHandler(handler)
    if hasattr(root, "_retailiq_configured"):
        del root._retailiq_configured

    yield

    for handler in list(root.handlers):
        root.removeHandler(handler)
    for handler in original_handlers:
        root.addHandler(handler)
    root.setLevel(original_level)
    if hasattr(root, "_retailiq_configured"):
        del root._retailiq_configured


def test_setup_logging_attaches_console_and_file_handlers():
    setup_logging(Settings(_env_file=None))

    root = logging.getLogger()
    handler_types = {type(h).__name__ for h in root.handlers}

    assert "StreamHandler" in handler_types
    assert "RotatingFileHandler" in handler_types


def test_setup_logging_is_idempotent():
    setup_logging(Settings(_env_file=None))
    handler_count_after_first_call = len(logging.getLogger().handlers)

    setup_logging(Settings(_env_file=None))
    handler_count_after_second_call = len(logging.getLogger().handlers)

    assert handler_count_after_first_call == handler_count_after_second_call


def test_setup_logging_honors_configured_log_level():
    setup_logging(Settings(_env_file=None, log_level="WARNING"))

    assert logging.getLogger().level == logging.WARNING


def test_setup_logging_degrades_gracefully_on_read_only_filesystem(monkeypatch):
    """Serverless platforms (Vercel, Lambda) ship a read-only deployment
    filesystem — setup_logging() must not raise, and the console handler
    (the one that actually reaches the platform's log capture) must still
    be attached.
    """

    def _raise_read_only(*args, **kwargs):
        raise OSError("Read-only file system")

    monkeypatch.setattr(logging_config, "RotatingFileHandler", _raise_read_only)

    setup_logging(Settings(_env_file=None))

    root = logging.getLogger()
    handler_types = {type(h).__name__ for h in root.handlers}
    assert "StreamHandler" in handler_types
    assert "RotatingFileHandler" not in handler_types
