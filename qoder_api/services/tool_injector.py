"""Inject tool definitions into the prompt as an instruction block."""
from __future__ import annotations

import json

from qoder_api.models.anthropic_types import Tool


_TOOL_INSTRUCTION_HEADER = """<available_tools>
To call a tool, output a JSON block on its own line in this exact format:
<tool_use>
{"type":"tool_use","id":"toolu_<uuid8>","name":"<tool_name>","input":{<arguments>}}
</tool_use>

You may call multiple tools. Each tool call must be a complete, valid JSON block.
After calling tools, continue with your response or wait for tool results.

Available tools:"""

_TOOL_INSTRUCTION_FOOTER = "</available_tools>"


def _format_tool(tool: Tool) -> str:
    """Format a single tool definition for the prompt."""
    schema_json = json.dumps(tool.input_schema.model_dump(exclude_unset=True), ensure_ascii=False)
    return f"""### {tool.name}
Description: {tool.description}
Input schema: {schema_json}"""


def inject_tools(tools: list[Tool]) -> str:
    """Return the tool instruction block to insert after the system prompt.

    Returns an empty string when no tools are provided.
    """
    if not tools:
        return ""

    lines = [_TOOL_INSTRUCTION_HEADER]
    for tool in tools:
        lines.append(_format_tool(tool))
    lines.append(_TOOL_INSTRUCTION_FOOTER)

    return "\n".join(lines)
