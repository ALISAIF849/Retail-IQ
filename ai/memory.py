"""Conversation memory: lets the assistant answer follow-up questions
("what about last quarter?") that only make sense in light of what was
asked before.

Built on LangChain's message types (``HumanMessage``/``AIMessage``) rather
than a LangChain ``Memory``/``Chain`` class — those primitives are stable,
minimal dataclasses, whereas the higher-level memory abstractions have
churned across LangChain versions. A bounded ``deque`` of typed messages
gets the same practical result (a windowed transcript to feed back into the
prompt) without depending on an API surface more likely to have moved.
"""

from __future__ import annotations

from collections import deque

from langchain_core.messages import AIMessage, BaseMessage, HumanMessage


class ConversationMemory:
    """A fixed-size window of the most recent user/assistant turns."""

    def __init__(self, max_turns: int = 10):
        # Two entries (human + AI) per turn.
        self._messages: deque[BaseMessage] = deque(maxlen=max_turns * 2)

    def add_user_message(self, content: str) -> None:
        self._messages.append(HumanMessage(content=content))

    def add_ai_message(self, content: str) -> None:
        self._messages.append(AIMessage(content=content))

    def clear(self) -> None:
        self._messages.clear()

    @property
    def messages(self) -> list[BaseMessage]:
        return list(self._messages)

    def as_transcript(self) -> str:
        """Render the window as plain text suitable for inserting into a
        prompt — e.g. "User: ...\\nAssistant: ...". Empty string when there's
        no history yet, so callers can drop it into a prompt unconditionally
        without a None-check.
        """
        if not self._messages:
            return ""
        lines = []
        for message in self._messages:
            speaker = "User" if isinstance(message, HumanMessage) else "Assistant"
            lines.append(f"{speaker}: {message.content}")
        return "\n".join(lines)
