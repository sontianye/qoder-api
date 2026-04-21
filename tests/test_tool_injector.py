"""Tests for tool_injector."""
from __future__ import annotations

from qoder_api.models.anthropic_types import Tool, ToolInputSchema
from qoder_api.services.tool_injector import inject_tools


def test_empty_tools() -> None:
    assert inject_tools([]) == ""


def test_single_tool() -> None:
    tool = Tool(
        name="bash",
        description="Execute a shell command",
        input_schema=ToolInputSchema(
            properties={"command": {"type": "string", "description": "Shell command"}},
            required=["command"],
        ),
    )
    result = inject_tools([tool])
    assert "<available_tools>" in result
    assert "</available_tools>" in result
    assert "### bash" in result
    assert "Execute a shell command" in result
    assert '"command"' in result


def test_multiple_tools() -> None:
    tools = [
        Tool(name="bash", description="Run shell"),
        Tool(name="read", description="Read file"),
    ]
    result = inject_tools(tools)
    assert result.count("### ") == 2
    assert "### bash" in result
    assert "### read" in result
