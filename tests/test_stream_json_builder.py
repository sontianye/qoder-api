"""Tests for stream_json_builder service."""
from __future__ import annotations

import pytest

from qoder_api.models.anthropic_types import AnthropicRequest, Message, ToolUseContent
from qoder_api.services.stream_json_builder import build_stream_json


def test_build_stream_json_simple():
    """Test building stream-json for simple user message."""
    request = AnthropicRequest(
        model="claude-3-opus",
        messages=[Message(role="user", content="Hello")],
    )

    messages = build_stream_json(request)
    assert len(messages) == 1
    assert messages[0]["role"] == "user"
    assert messages[0]["content"][0]["text"] == "Hello"


def test_build_stream_json_with_system():
    """Test building stream-json with system prompt."""
    request = AnthropicRequest(
        model="claude-3-opus",
        system="You are a helpful assistant",
        messages=[Message(role="user", content="Hello")],
    )

    messages = build_stream_json(request)
    assert len(messages) == 2
    assert messages[0]["role"] == "system"
    assert messages[0]["content"][0]["text"] == "You are a helpful assistant"
    assert messages[1]["role"] == "user"


def test_build_stream_json_with_tool_call():
    """Test building stream-json with tool call."""
    request = AnthropicRequest(
        model="claude-3-opus",
        messages=[Message(
            role="assistant",
            content=[ToolUseContent(
                type="tool_use",
                id="toolu_123",
                name="bash",
                input={"command": "ls"},
            )],
        )],
    )

    messages = build_stream_json(request)
    assert len(messages) == 1
    assert messages[0]["role"] == "assistant"
    assert messages[0]["content"][0]["type"] == "function"
    assert messages[0]["content"][0]["name"] == "bash"


def test_build_stream_json_conversation_history():
    """Test building stream-json with conversation history."""
    request = AnthropicRequest(
        model="claude-3-opus",
        messages=[
            Message(role="user", content="First message"),
            Message(role="assistant", content="First response"),
            Message(role="user", content="Second message"),
        ],
    )

    messages = build_stream_json(request)
    assert len(messages) == 3
    assert messages[0]["role"] == "user"
    assert messages[1]["role"] == "assistant"
    assert messages[2]["role"] == "user"


def test_build_stream_json_empty_content():
    """Test building stream-json with empty content."""
    request = AnthropicRequest(
        model="claude-3-opus",
        messages=[Message(role="user", content="")],
    )

    messages = build_stream_json(request)
    assert len(messages) == 1
    assert messages[0]["content"][0]["text"] == ""
