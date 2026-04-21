"""Parse tool_use blocks from model output text."""
from __future__ import annotations

import json
import logging
import re
import uuid
from typing import Any

from qoder_api.models.anthropic_types import ResponseToolUseBlock

logger = logging.getLogger(__name__)

# Match <tool_use> ... JSON ... </tool_use>
_TOOL_USE_PATTERN = re.compile(
    r"<tool_use>\s*(\{.*?\})\s*</tool_use>",
    re.DOTALL,
)


def _make_tool_id() -> str:
    """Generate an Anthropic-style tool_use id."""
    return f"toolu_{uuid.uuid4().hex[:8]}"


def _validate_tool_call(data: dict[str, Any]) -> ResponseToolUseBlock | None:
    """Validate parsed JSON and build a ResponseToolUseBlock."""
    if not isinstance(data, dict):
        return None

    name = data.get("name")
    input_data = data.get("input")
    if not name or input_data is None:
        return None

    return ResponseToolUseBlock(
        id=data.get("id") or _make_tool_id(),
        name=name,
        input=input_data if isinstance(input_data, dict) else {},
    )


def parse_tool_calls(text: str) -> tuple[str, list[ResponseToolUseBlock]]:
    """Extract tool_use blocks from text.

    Returns:
        (remaining_text, list_of_tool_use_blocks)
    """
    tools: list[ResponseToolUseBlock] = []

    def _replacer(match: re.Match) -> str:
        raw = match.group(1)
        try:
            data = json.loads(raw)
        except json.JSONDecodeError:
            logger.warning("Failed to parse tool_use JSON: %s", raw[:200])
            return match.group(0)  # leave unchanged

        tool = _validate_tool_call(data)
        if tool:
            tools.append(tool)
            return ""  # remove from text
        return match.group(0)

    remaining = _TOOL_USE_PATTERN.sub(_replacer, text)
    return remaining, tools


class ToolCallAccumulator:
    """Streaming accumulator that detects <tool_use> ... </tool_use> boundaries.

    While accumulating, text deltas are suppressed.  Once a complete tool call
    is captured it is yielded and accumulation resets.
    """

    def __init__(self) -> None:
        self._buffer: str = ""
        self._accumulating: bool = False
        self._complete_tools: list[ResponseToolUseBlock] = []

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def feed(self, text: str) -> tuple[str, list[ResponseToolUseBlock]]:
        """Feed new text into the accumulator.

        Returns:
            (text_to_forward, newly_completed_tools)
        """
        if not self._accumulating:
            # Look for the opening tag
            self._buffer += text
            start_idx = self._buffer.find("<tool_use>")
            if start_idx == -1:
                # No start tag yet — forward everything except a trailing partial
                # that could be the start of "<tool_use>".
                lt_idx = self._buffer.find("<")
                margin = len("<tool_use>")
                if lt_idx != -1 and len(self._buffer) - lt_idx < margin:
                    # Keep from '<' onward as safety margin
                    forward = self._buffer[:lt_idx]
                    self._buffer = self._buffer[lt_idx:]
                else:
                    forward = self._buffer
                    self._buffer = ""
                return forward, []
            # Start tag found — switch to accumulation mode
            forward = self._buffer[:start_idx]
            self._buffer = self._buffer[start_idx:]
            self._accumulating = True
            # Continue processing the buffer (may already contain closing tag)
            _, tools = self._drain()
            return forward, tools
        else:
            self._buffer += text
            return self._drain()

    @property
    def is_accumulating(self) -> bool:
        return self._accumulating

    def flush(self) -> list[ResponseToolUseBlock]:
        """Force-flush any remaining buffer.  Called at stream end."""
        if not self._buffer:
            return []

        # Try strict parse first (complete <tool_use>...</tool_use>)
        _, tools = parse_tool_calls(self._buffer)
        if tools:
            self._buffer = ""
            self._accumulating = False
            return tools

        # If there's an incomplete tool_use (opening tag but no closing tag),
        # try to extract the JSON anyway
        start_idx = self._buffer.find("<tool_use>")
        if start_idx != -1:
            json_start = start_idx + len("<tool_use>")
            end_idx = self._buffer.find("</tool_use>", json_start)
            if end_idx != -1:
                raw = self._buffer[json_start:end_idx]
            else:
                raw = self._buffer[json_start:]
            raw = raw.strip()
            try:
                data = json.loads(raw)
                tool = _validate_tool_call(data)
                if tool:
                    self._buffer = ""
                    self._accumulating = False
                    return [tool]
            except json.JSONDecodeError:
                pass

        self._buffer = ""
        self._accumulating = False
        return []

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _drain(self) -> tuple[str, list[ResponseToolUseBlock]]:
        """Attempt to extract completed tool calls from the buffer."""
        text_out = ""
        tools_out: list[ResponseToolUseBlock] = []

        while True:
            end_idx = self._buffer.find("</tool_use>")
            if end_idx == -1:
                break

            # Extract the complete block including tags
            block = self._buffer[: end_idx + len("</tool_use>")]
            remaining_text, tools = parse_tool_calls(block)
            text_out += remaining_text
            tools_out.extend(tools)

            self._buffer = self._buffer[end_idx + len("</tool_use>"):]

            # Check if another <tool_use> starts immediately after
            if "<tool_use>" not in self._buffer:
                # Forward any remaining plain text
                text_out += self._buffer
                self._buffer = ""
                self._accumulating = False
                break

        return text_out, tools_out
