"""Convert Anthropic structured messages into a flat prompt string."""
from __future__ import annotations

from typing import Any

from qoder_api.config import settings
from qoder_api.models.anthropic_types import (
    AnthropicRequest,
    ContentBlock,
    Message,
    TextContent,
    ToolResultContent,
    ToolUseContent,
)


def _format_content(content: str | list[ContentBlock]) -> str:
    """Turn a message content (string or list of blocks) into plain text."""
    if isinstance(content, str):
        return content

    parts: list[str] = []
    for block in content:
        if isinstance(block, TextContent):
            parts.append(block.text)
        elif isinstance(block, ToolUseContent):
            parts.append(
                f"[TOOL_CALL id={block.id} name={block.name}]\n"
                f"{block.input}\n"
                f"[/TOOL_CALL]"
            )
        elif isinstance(block, ToolResultContent):
            inner = block.content
            if isinstance(inner, list):
                inner = "\n".join(b.text for b in inner if isinstance(b, TextContent))
            parts.append(
                f"[TOOL_RESULT id={block.tool_use_id}]\n"
                f"{inner}\n"
                f"[/TOOL_RESULT]"
            )
        else:
            # Image or unknown — skip for text-only backends
            pass
    return "\n".join(parts)


def _format_message(msg: Message) -> str:
    """Format a single message into tagged text."""
    role = msg.role.upper()
    body = _format_content(msg.content)
    return f"[{role}]\n{body}\n[/{role}]"


def build_prompt(request: AnthropicRequest) -> str:
    """Build the complete flat prompt for qodercli.

    Order:
      1. [SYSTEM] ... [/SYSTEM]   (if present)
      2. <available_tools> ... </available_tools>  (injected by caller)
      3. Conversation history (most recent N turns)
    """
    pieces: list[str] = []

    # System prompt
    system_text = request.system_text()
    if system_text:
        pieces.append(f"[SYSTEM]\n{system_text}\n[/SYSTEM]")

    # Messages — keep only the most recent N turns
    max_turns = settings.max_conversation_turns
    messages = request.messages[-max_turns:] if len(request.messages) > max_turns else request.messages

    for msg in messages:
        pieces.append(_format_message(msg))

    return "\n\n".join(pieces)
