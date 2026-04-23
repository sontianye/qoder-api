"""Tests for streaming state machine and SSE writer."""
from __future__ import annotations

from qoder_api.models.anthropic_types import ResponseToolUseBlock
from qoder_api.streaming.state_machine import StreamState, feed_text, finalize
from qoder_api.streaming import sse_writer


def test_sse_message_start() -> None:
    event = sse_writer.message_start("msg_123", "claude-3-opus")
    assert 'event: message_start' in event
    assert '"id":"msg_123"' in event


def test_sse_text_delta() -> None:
    event = sse_writer.text_delta(0, "hello")
    assert 'event: content_block_delta' in event
    assert '"text":"hello"' in event


def test_state_machine_text_only() -> None:
    state = StreamState(model="claude-3-opus")
    events = feed_text(state, "Hello world")
    assert any("content_block_start" in e for e in events)
    assert any("text_delta" in e for e in events)
    assert state.block_open
    assert state.block_type == "text"


def test_state_machine_finalize() -> None:
    state = StreamState(model="claude-3-opus")
    feed_text(state, "Hello")
    events = finalize(state)
    assert any("content_block_stop" in e for e in events)
    assert any("message_delta" in e for e in events)
    assert any("message_stop" in e for e in events)
    assert not state.block_open


def test_state_machine_tool_use_transition() -> None:
    from qoder_api.models.qoder_types import QoderContentItem
    from qoder_api.streaming.state_machine import feed_function

    state = StreamState(model="claude-3-opus")
    # First some text
    events = feed_text(state, "Let me check ")
    assert any("text_delta" in e for e in events)

    # Then a tool_use block
    function_item = QoderContentItem(
        type="function",
        id="toolu_abc",
        name="bash",
        input='{"command": "ls"}',
    )
    events = feed_function(state, function_item)
    # Should have closed text block, started tool_use, sent input_json_delta, stopped tool_use
    assert any("content_block_stop" in e for e in events)
    assert any('"tool_use"' in e for e in events)
    assert any("input_json_delta" in e for e in events)


def test_state_machine_multiple_tools() -> None:
    from qoder_api.models.qoder_types import QoderContentItem
    from qoder_api.streaming.state_machine import feed_function

    state = StreamState(model="claude-3-opus")
    events = []
    events.extend(feed_text(state, "Starting "))

    # Two function calls
    func1 = QoderContentItem(type="function", name="bash", input="{}")
    func2 = QoderContentItem(type="function", name="read", input="{}")
    events.extend(feed_function(state, func1))
    events.extend(feed_function(state, func2))
    events.extend(finalize(state))

    # Two tool_use blocks + final close
    starts = [e for e in events if "content_block_start" in e and '"tool_use"' in e]
    assert len(starts) == 2
