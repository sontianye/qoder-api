"""Build NDJSON input for qodercli --input-format stream-json."""
from __future__ import annotations

import json
import logging
from typing import TYPE_CHECKING

from qoder_api.models.anthropic_types import (
    AnthropicRequest,
    ContentBlock,
    ImageContent,
    Message,
    TextContent,
    ToolResultContent,
    ToolUseContent,
)

if TYPE_CHECKING:
    from collections.abc import Mapping

logger = logging.getLogger(__name__)

# qodercli stream-json message types
_QODER_USER = "user"
_QODER_ASSISTANT = "assistant"
_QODER_SYSTEM = "system"


def _build_content_items(content: str | list[ContentBlock]) -> list[Mapping]:
    """Convert Anthropic content blocks to qodercli content items."""
    if isinstance(content, str):
        return [{"type": "text", "text": content}]

    items = []
    for block in content:
        if isinstance(block, TextContent):
            items.append({"type": "text", "text": block.text})
        elif isinstance(block, ToolUseContent):
            items.append({
                "type": "function",
                "name": block.name,
                "input": json.dumps(block.input),
            })
        elif isinstance(block, ToolResultContent):
            content_str = block.content
            if isinstance(content_str, list):
                content_str = "\n".join(b.text for b in content_str if isinstance(b, TextContent))
            items.append({
                "type": "tool_result",
                "tool_use_id": block.tool_use_id,
                "content": content_str,
            })
        elif isinstance(block, ImageContent):
            logger.warning("Image content not yet supported, skipping")
        else:
            logger.warning("Unknown content block type: %s", type(block))

    return items


def _convert_message(msg: Message) -> Mapping:
    """Convert an Anthropic message to qodercli format."""
    role = _QODER_ASSISTANT if msg.role == "assistant" else _QODER_USER

    return {
        "role": role,
        "content": _build_content_items(msg.content),
    }


def build_stream_json(request: AnthropicRequest) -> list[Mapping]:
    """Build complete qodercli stream-json input structure.

    Returns a list of message dicts ready for NDJSON serialization.
    The caller should write these as JSON lines to qodercli stdin.
    """
    messages = []

    # Add system message if present
    system_text = request.system_text()
    if system_text:
        messages.append({
            "role": _QODER_SYSTEM,
            "content": [{"type": "text", "text": system_text}],
        })

    # Add conversation history
    for msg in request.messages:
        messages.append(_convert_message(msg))

    return messages
