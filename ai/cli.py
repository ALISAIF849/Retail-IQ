"""Interactive CLI for RetailIQ's AI assistant.

Usage:
    python -m ai.cli
"""

from __future__ import annotations

import logging
import sys

from ai.assistant import RetailIQAssistant
from ai.exceptions import AIError
from configs.logging_config import setup_logging
from etl.loader import get_engine

logger = logging.getLogger(__name__)


def main() -> int:
    setup_logging()
    engine = get_engine()
    assistant = RetailIQAssistant(engine)

    print("RetailIQ AI Assistant — ask a business question in plain English.")
    print("Type 'exit' or press Ctrl+C to quit.\n")

    while True:
        try:
            question = input("> ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            break

        if not question:
            continue
        if question.lower() in {"exit", "quit"}:
            break

        try:
            answer = assistant.ask(question)
        except AIError as exc:
            print(f"Sorry, I couldn't answer that: {exc}\n")
            continue

        print(f"\nSQL:\n{answer.sql}\n")
        print(f"Insight:\n{answer.insight}\n")

    return 0


if __name__ == "__main__":
    sys.exit(main())
