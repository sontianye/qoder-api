"""Tests for prompt_builder."""
from __future__ import annotations

from qoder_api.models.anthropic_types import (
    AnthropicRequest,
    Message,
    TextContent,
    ToolResultContent,
    ToolUseContent,
)
from qoder_api.services.prompt_builder import build_prompt


def test_simple_user_message() -> None:
    req = AnthropicRequest(
        model="claude-3-opus",
        messages=[Message(role="user", content="Hello")],
    )
    prompt = build_prompt(req)
    assert "[USER]" in prompt
    assert "Hello" in prompt
    assert "[/USER]" in prompt
    assert "[SYSTEM]" not in prompt


def test_system_and_messages() -> None:
    req = AnthropicRequest(
        model="claude-3-opus",
        system="You are a helpful assistant.",
        messages=[
            Message(role="user", content="Hi"),
            Message(role="assistant", content="Hello!"),
        ],
    )
    prompt = build_prompt(req)
    assert "[SYSTEM]" in prompt
    assert "You are a helpful assistant." in prompt
    assert "[/SYSTEM]" in prompt
    assert "[USER]" in prompt
    assert "[ASSISTANT]" in prompt


def test_tool_use_in_history() -> None:
    req = AnthropicRequest(
        model="claude-3-opus",
        messages=[
            Message(
                role="assistant",
                content=[
                    ToolUseContent(type="tool_use", id="toolu_abc", name="bash", input={"command": "ls"}),
                ],
            ),
            Message(
                role="user",
                content=[
                    ToolResultContent(type="tool_result", tool_use_id="toolu_abc", content="file.txt"),
                ],
            ),
        ],
    )
    prompt = build_prompt(req)
    assert "[TOOL_CALL id=toolu_abc name=bash]" in prompt
    assert "[TOOL_RESULT id=toolu_abc]" in prompt


def test_max_turns_trimming(monkeypatch) -> None:
    monkeypatch.setattr("qoder_api.config.settings.max_conversation_turns", 3)
    req = AnthropicRequest(
        model="claude-3-opus",
        messages=[
            Message(role="user", content="1"),
            Message(role="assistant", content="2"),
            Message(role="user", content="3"),
            Message(role="assistant", content="4"),
            Message(role="user", content="5"),
        ],
    )
    prompt = build_prompt(req)
    assert "1" not in prompt
    assert "2" not in prompt
    assert "3" in prompt
    assert "4" in prompt
    assert "5" in prompt
