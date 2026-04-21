"""Pydantic models for qodercli NDJSON output."""
from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class QoderContentItem(BaseModel):
    """A single item inside message.content array."""
    model_config = {"extra": "allow"}

    type: str = ""          # "text", "function", "tool_result", "reasoning", "finish"
    text: str = ""
    id: str = ""
    name: str = ""
    input: str = ""
    thinking: str = ""
    reason: str = ""
    tool_use_id: str = ""
    finished: bool = False


class QoderMessage(BaseModel):
    """The nested message object in qodercli output."""
    model_config = {"extra": "allow"}

    id: str = ""
    role: str = ""
    content: list[QoderContentItem] = Field(default_factory=list)
    status: str = ""


class QoderLine(BaseModel):
    """One line of qodercli stream-json output."""
    model_config = {"extra": "allow"}

    type: str = ""          # "system", "assistant", "user", "result"
    subtype: str = ""       # "init", "message", "success"
    message: QoderMessage = Field(default_factory=QoderMessage)
    done: bool = False


def parse_ndjson_line(raw: str) -> QoderLine | None:
    """Parse a single NDJSON line. Returns None on parse failure."""
    import json
    raw = raw.strip()
    if not raw:
        return None
    try:
        data = json.loads(raw)
        if isinstance(data, dict):
            return QoderLine.model_validate(data)
    except (json.JSONDecodeError, Exception):
        pass
    return None
