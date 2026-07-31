"""Unit tests for ai.memory.ConversationMemory. No LLM, no database."""

from ai.memory import ConversationMemory


def test_empty_memory_has_empty_transcript():
    memory = ConversationMemory()
    assert memory.as_transcript() == ""
    assert memory.messages == []


def test_records_user_and_ai_messages_in_order():
    memory = ConversationMemory()
    memory.add_user_message("What were total sales last month?")
    memory.add_ai_message("Total sales were $12,345.")

    transcript = memory.as_transcript()
    assert "User: What were total sales last month?" in transcript
    assert "Assistant: Total sales were $12,345." in transcript
    assert transcript.index("User:") < transcript.index("Assistant:")


def test_window_is_bounded_to_max_turns():
    memory = ConversationMemory(max_turns=2)
    for i in range(5):
        memory.add_user_message(f"question {i}")
        memory.add_ai_message(f"answer {i}")

    # Only the most recent 2 turns (4 messages) should survive.
    assert len(memory.messages) == 4
    transcript = memory.as_transcript()
    assert "question 4" in transcript
    assert "question 0" not in transcript


def test_clear_empties_the_memory():
    memory = ConversationMemory()
    memory.add_user_message("hello")
    memory.clear()
    assert memory.as_transcript() == ""
