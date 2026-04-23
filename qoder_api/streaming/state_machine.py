"""Streaming state machine for native function calling."""
from __future__ import annotations

import json
import uuid
from dataclasses import dataclass, field

from qoder_api.models.anthropic_types import ResponseToolUseBlock
from qoder_api.models.qoder_types import QoderContentItem
from qoder_api.services.function_parser import parse_function_item
from qoder_api.streaming import sse_writer


@dataclass
class StreamState:
    """Mutable state for a single streaming response."""
    message_id: str = field(default_factory=lambda: f"msg_{uuid.uuid4().hex[:12]}")
    model: str = ""
    block_index: int = 0
    block_open: bool = False
    block_type: str = "text"
    input_tokens: int = 0
    output_tokens: int = 0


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
    json_text = json.dumps(tool.input, ensure_ascii=False, separators=(",", ":"))
    events.append(sse_writer.input_json_delta(state.block_index, json_text))
    events.extend(_close_block(state))
    return events


def feed_text(state: StreamState, text: str) -> list[str]:
    """Process a chunk of text from qodercli.

    Returns a list of SSE event strings to emit.
    """
    events: list[str] = []

    if text:
        if state.block_type != "text" or not state.block_open:
            events.extend(_close_block(state))
            events.extend(_begin_text_block(state))
        events.append(sse_writer.text_delta(state.block_index, text))

    return events


def feed_function(state: StreamState, item: QoderContentItem) -> list[str]:
    """Process a function call item from qodercli.

    Returns a list of SSE event strings to emit.
    """
    tool_call = parse_function_item(item)
    if not tool_call:
        return []

    events: list[str] = []
    if state.block_open and state.block_type == "text":
        events.extend(_close_block(state))

    events.extend(_start_tool_use(state, tool_call))
    events.extend(_finish_tool_use(state, tool_call))
    return events


def finalize(state: StreamState) -> list[str]:
    """Close any open blocks and end the stream."""
    events: list[str] = []
    events.extend(_close_block(state))
    events.append(sse_writer.message_delta("end_turn"))
    events.append(sse_writer.message_stop())
    return events
