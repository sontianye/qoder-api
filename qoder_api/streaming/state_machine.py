"""Streaming state machine: manages text block <-> tool_use block transitions."""
from __future__ import annotations

import json
import uuid
from dataclasses import dataclass, field
from typing import Any

from qoder_api.services.tool_parser import ToolCallAccumulator, ResponseToolUseBlock
from qoder_api.streaming import sse_writer


@dataclass
class StreamState:
    """Mutable state for a single streaming response."""
    message_id: str = field(default_factory=lambda: f"msg_{uuid.uuid4().hex[:12]}")
    model: str = ""
    block_index: int = 0
    block_open: bool = False
    block_type: str = "text"          # "text" | "tool_use"
    accumulator: ToolCallAccumulator = field(default_factory=ToolCallAccumulator)
    input_tokens: int = 0
    output_tokens: int = 0

    # Internal — buffer for the *current* text block so we can retroactively
    # close it when a tool_use is detected inside accumulated text.
    _pending_text: str = ""


def _begin_text_block(state: StreamState) -> list[str]:
    """Emit events to start a new text block."""
    events: list[str] = []
    if not state.block_open:
        events.append(sse_writer.content_block_start(state.block_index, "text"))
        state.block_open = True
        state.block_type = "text"
    return events


def _close_block(state: StreamState) -> list[str]:
    """Emit events to close the currently open block."""
    events: list[str] = []
    if state.block_open:
        events.append(sse_writer.content_block_stop(state.block_index))
        state.block_index += 1
        state.block_open = False
    return events


def _start_tool_use(state: StreamState, tool: ResponseToolUseBlock) -> list[str]:
    """Close current text block and emit tool_use block start."""
    events = _close_block(state)
    events.append(sse_writer.content_block_start(
        state.block_index,
        "tool_use",
        tool_use_id=tool.id,
        tool_use_name=tool.name,
    ))
    state.block_open = True
    state.block_type = "tool_use"
    return events


def _finish_tool_use(state: StreamState, tool: ResponseToolUseBlock) -> list[str]:
    """Emit the JSON delta for the tool_use input and close the block."""
    events: list[str] = []
    # Anthropic expects the *entire* JSON as a sequence of input_json_delta.
    # We send it in one chunk for simplicity.
    json_text = json.dumps(tool.input, ensure_ascii=False, separators=(",", ":"))
    events.append(sse_writer.input_json_delta(state.block_index, json_text))
    events.extend(_close_block(state))
    return events


def feed_text(state: StreamState, text: str) -> list[str]:
    """Process a chunk of plain text from qodercli.

    Returns a list of SSE event strings to emit.
    """
    events: list[str] = []

    # Feed into the accumulator first — it may detect complete tool calls
    forward_text, new_tools = state.accumulator.feed(text)

    if forward_text:
        if state.block_type != "text" or not state.block_open:
            events.extend(_close_block(state))
            events.extend(_begin_text_block(state))
        events.append(sse_writer.text_delta(state.block_index, forward_text))
        state._pending_text += forward_text

    for tool in new_tools:
        # A tool call was completed — close text block, emit tool_use block
        if state.block_open and state.block_type == "text":
            events.extend(_close_block(state))
        events.extend(_start_tool_use(state, tool))
        events.extend(_finish_tool_use(state, tool))

    return events


def finalize(state: StreamState) -> list[str]:
    """Drain any remaining accumulator buffer and close open blocks."""
    events: list[str] = []

    # Flush accumulator — may yield more tool calls
    remaining_tools = state.accumulator.flush()
    for tool in remaining_tools:
        if state.block_open and state.block_type == "text":
            events.extend(_close_block(state))
        events.extend(_start_tool_use(state, tool))
        events.extend(_finish_tool_use(state, tool))

    # Forward any leftover plain text in the accumulator buffer
    if state.accumulator._buffer and not state.accumulator.is_accumulating:
        leftover = state.accumulator._buffer
        if state.block_type != "text" or not state.block_open:
            events.extend(_close_block(state))
            events.extend(_begin_text_block(state))
        events.append(sse_writer.text_delta(state.block_index, leftover))

    events.extend(_close_block(state))
    events.append(sse_writer.message_delta("end_turn"))
    events.append(sse_writer.message_stop())
    return events
