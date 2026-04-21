"""Tests for tool_parser."""
from __future__ import annotations

from qoder_api.services.tool_parser import ToolCallAccumulator, parse_tool_calls


def test_no_tool_calls() -> None:
    text = "This is a plain response."
    remaining, tools = parse_tool_calls(text)
    assert remaining == text
    assert tools == []


def test_single_tool_call() -> None:
    text = 'Hello\n<tool_use>{"type":"tool_use","id":"toolu_abc","name":"bash","input":{"command":"ls"}}</tool_use>\nDone'
    remaining, tools = parse_tool_calls(text)
    assert "Hello" in remaining
    assert "Done" in remaining
    assert "<tool_use>" not in remaining
    assert len(tools) == 1
    assert tools[0].name == "bash"
    assert tools[0].input == {"command": "ls"}
    assert tools[0].id == "toolu_abc"


def test_multiple_tool_calls() -> None:
    text = (
        '<tool_use>{"type":"tool_use","name":"bash","input":{"command":"ls"}}</tool_use>'
        '\n'
        '<tool_use>{"type":"tool_use","name":"read","input":{"path":"/etc/passwd"}}</tool_use>'
    )
    remaining, tools = parse_tool_calls(text)
    assert len(tools) == 2
    assert tools[0].name == "bash"
    assert tools[1].name == "read"


def test_auto_generates_id() -> None:
    text = '<tool_use>{"type":"tool_use","name":"bash","input":{}}</tool_use>'
    _, tools = parse_tool_calls(text)
    assert tools[0].id.startswith("toolu_")


def test_invalid_json_ignored() -> None:
    text = '<tool_use>not valid json</tool_use>'
    remaining, tools = parse_tool_calls(text)
    assert "not valid json" in remaining
    assert tools == []


def test_accumulator_basic() -> None:
    acc = ToolCallAccumulator()
    forward, tools = acc.feed("Hello ")
    assert forward == "Hello "
    assert tools == []

    forward, tools = acc.feed('world <tool_use>{"name":"bash","input":{}}')
    assert "world " in forward
    assert tools == []
    assert acc.is_accumulating

    forward, tools = acc.feed('</tool_use> more')
    assert " more" in forward
    assert len(tools) == 1
    assert not acc.is_accumulating


def test_accumulator_flush() -> None:
    acc = ToolCallAccumulator()
    acc.feed('<tool_use>{"name":"bash","input":{}}')
    tools = acc.flush()
    assert len(tools) == 1
    assert not acc.is_accumulating
