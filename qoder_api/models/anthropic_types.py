"""Pydantic models for Anthropic Messages API request/response."""
from __future__ import annotations

from typing import Any, Literal, Union

from pydantic import BaseModel, Field


# ---------------------------------------------------------------------------
# Content block types (inbound — what Claude Code sends us)
# ---------------------------------------------------------------------------

class TextContent(BaseModel):
    type: Literal["text"]
    text: str


class ImageSource(BaseModel):
    type: Literal["base64", "url"]
    media_type: str = ""
    data: str = ""
    url: str = ""


class ImageContent(BaseModel):
    type: Literal["image"]
    source: ImageSource


class ToolUseContent(BaseModel):
    type: Literal["tool_use"]
    id: str
    name: str
    input: dict[str, Any] = Field(default_factory=dict)


class ToolResultContent(BaseModel):
    type: Literal["tool_result"]
    tool_use_id: str
    content: Union[str, list[TextContent]] = ""
    is_error: bool = False


ContentBlock = Union[TextContent, ImageContent, ToolUseContent, ToolResultContent]


# ---------------------------------------------------------------------------
# Message
# ---------------------------------------------------------------------------

class Message(BaseModel):
    role: Literal["user", "assistant"]
    content: Union[str, list[ContentBlock]]


# ---------------------------------------------------------------------------
# Tool definition
# ---------------------------------------------------------------------------

class ToolInputSchema(BaseModel):
    model_config = {"extra": "allow"}
    type: str = "object"
    properties: dict[str, Any] = Field(default_factory=dict)
    required: list[str] = Field(default_factory=list)


class Tool(BaseModel):
    name: str
    description: str = ""
    input_schema: ToolInputSchema = Field(default_factory=ToolInputSchema)


# ---------------------------------------------------------------------------
# Request
# ---------------------------------------------------------------------------

class AnthropicRequest(BaseModel):
    model_config = {"extra": "ignore"}

    model: str
    messages: list[Message]
    max_tokens: int = 4096
    system: Union[str, list[TextContent]] = ""
    tools: list[Tool] = Field(default_factory=list)
    tool_choice: dict[str, Any] = Field(default_factory=dict)
    stream: bool = False
    temperature: float | None = None
    top_p: float | None = None
    stop_sequences: list[str] = Field(default_factory=list)

    def system_text(self) -> str:
        if isinstance(self.system, str):
            return self.system
        return "\n".join(b.text for b in self.system if isinstance(b, TextContent))


# ---------------------------------------------------------------------------
# Response content blocks (outbound — what we return to Claude Code)
# ---------------------------------------------------------------------------

class ResponseTextBlock(BaseModel):
    type: Literal["text"] = "text"
    text: str


class ResponseToolUseBlock(BaseModel):
    type: Literal["tool_use"] = "tool_use"
    id: str
    name: str
    input: dict[str, Any]


ResponseContentBlock = Union[ResponseTextBlock, ResponseToolUseBlock]


# ---------------------------------------------------------------------------
# Usage
# ---------------------------------------------------------------------------

class Usage(BaseModel):
    input_tokens: int = 0
    output_tokens: int = 0
    cache_creation_input_tokens: int = 0
    cache_read_input_tokens: int = 0


# ---------------------------------------------------------------------------
# Non-streaming response
# ---------------------------------------------------------------------------

class AnthropicResponse(BaseModel):
    id: str
    type: Literal["message"] = "message"
    role: Literal["assistant"] = "assistant"
    content: list[ResponseContentBlock]
    model: str
    stop_reason: str = "end_turn"
    stop_sequence: str | None = None
    usage: Usage = Field(default_factory=Usage)


# ---------------------------------------------------------------------------
# count_tokens request
# ---------------------------------------------------------------------------

class CountTokensRequest(BaseModel):
    model_config = {"extra": "ignore"}
    model: str
    messages: list[Message]
    system: Union[str, list[TextContent]] = ""
    tools: list[Tool] = Field(default_factory=list)
