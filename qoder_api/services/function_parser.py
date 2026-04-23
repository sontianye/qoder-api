"""Parse native function calls from qodercli output."""
from __future__ import annotations

import json
import logging
import uuid

from qoder_api.models.anthropic_types import ResponseToolUseBlock
from qoder_api.models.qoder_types import QoderContentItem

logger = logging.getLogger(__name__)


def _make_tool_id() -> str:
    """Generate an Anthropic-style tool_use id."""
    return f"toolu_{uuid.uuid4().hex[:8]}"


def parse_function_item(item: QoderContentItem) -> ResponseToolUseBlock | None:
    """Convert a qodercli function item to Anthropic tool_use block.

    Args:
        item: A QoderContentItem with type="function"

    Returns:
        ResponseToolUseBlock or None if parsing fails.
    """
    if item.type != "function":
        return None

    if not item.name:
        logger.warning("Function item missing name: %s", item)
        return None

    # Parse input JSON (qodercli stores it as string)
    input_data = {}
    if item.input:
        try:
            input_data = json.loads(item.input) if isinstance(item.input, str) else item.input
        except json.JSONDecodeError:
            logger.warning("Failed to parse function input: %s", item.input[:200])
            input_data = {}

    return ResponseToolUseBlock(
        id=item.id or _make_tool_id(),
        name=item.name,
        input=input_data,
    )


def extract_function_calls(items: list[QoderContentItem]) -> list[ResponseToolUseBlock]:
    """Extract all function calls from qodercli content items.

    Returns a list of ResponseToolUseBlock objects.
    """
    tool_calls = []
    for item in items:
        tool_call = parse_function_item(item)
        if tool_call:
            tool_calls.append(tool_call)
    return tool_calls
