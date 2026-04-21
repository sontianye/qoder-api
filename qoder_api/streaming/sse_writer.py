"""Serialize events into Anthropic-compatible SSE lines."""
from __future__ import annotations

import json
from typing import Any


def _dump(data: dict[str, Any]) -> str:
    return json.dumps(data, ensure_ascii=False, separators=(",", ":"))


def event(
    event_type: str,
    data: dict[str, Any],
) -> str:
    """Return one SSE event block (ends with two newlines)."""
    return f"event: {event_type}\ndata: {_dump(data)}\n\n"


def message_start(
    message_id: str,
    model: str,
    usage_input_tokens: int = 0,
    usage_output_tokens: int = 0,
) -> str:
    return event("message_start", {
        "type": "message",
        "id": message_id,
        "role": "assistant",
        "model": model,
        "content": [],
        "stop_reason": None,
        "stop_sequence": None,
        "usage": {
            "input_tokens": usage_input_tokens,
            "output_tokens": usage_output_tokens,
        },
    })


def content_block_start(
    index: int,
    block_type: str,
    tool_use_id: str = "",
    tool_use_name: str = "",
) -> str:
    payload: dict[str, Any] = {"type": block_type}
    if block_type == "tool_use":
        payload["id"] = tool_use_id
        payload["name"] = tool_use_name
        payload["input"] = {}
    else:
        payload["text"] = ""
    return event("content_block_start", {
        "type": "content_block_start",
        "index": index,
        "content_block": payload,
    })


def text_delta(index: int, text: str) -> str:
    return event("content_block_delta", {
        "type": "content_block_delta",
        "index": index,
        "delta": {"type": "text_delta", "text": text},
    })


def input_json_delta(index: int, partial_json: str) -> str:
    return event("content_block_delta", {
        "type": "content_block_delta",
        "index": index,
        "delta": {"type": "input_json_delta", "partial_json": partial_json},
    })


def content_block_stop(index: int) -> str:
    return event("content_block_stop", {
        "type": "content_block_stop",
        "index": index,
    })


def message_delta(stop_reason: str = "end_turn") -> str:
    return event("message_delta", {
        "type": "message_delta",
        "delta": {"stop_reason": stop_reason, "stop_sequence": None},
        "usage": {"output_tokens": 0},
    })


def message_stop() -> str:
    return event("message_stop", {"type": "message_stop"})
