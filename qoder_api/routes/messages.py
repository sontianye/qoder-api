"""POST /v1/messages — non-streaming and streaming."""
from __future__ import annotations

import logging
import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Header, Request
from fastapi.responses import JSONResponse, StreamingResponse

from qoder_api.config import settings
from qoder_api.errors import bad_request, internal_error, timeout_error, unauthorized
from qoder_api.models.anthropic_types import (
    AnthropicRequest,
    AnthropicResponse,
    ResponseTextBlock,
    ResponseToolUseBlock,
    Usage,
)
from qoder_api.services.model_mapper import map_model
from qoder_api.services.prompt_builder import build_prompt
from qoder_api.services.tool_injector import inject_tools
from qoder_api.services.tool_parser import parse_tool_calls
from qoder_api.services.qodercli import QoderTimeoutError, run_qodercli
from qoder_api.streaming.state_machine import StreamState, feed_text, finalize
from qoder_api.streaming import sse_writer

logger = logging.getLogger(__name__)
router = APIRouter()


# ---------------------------------------------------------------------------
# Auth dependency
# ---------------------------------------------------------------------------

async def _verify_api_key(
    x_api_key: Annotated[str | None, Header()] = None,
    authorization: Annotated[str | None, Header()] = None,
) -> None:
    if not settings.api_key:
        return  # no auth required

    provided = ""
    if x_api_key:
        provided = x_api_key
    elif authorization and authorization.lower().startswith("bearer "):
        provided = authorization[7:]

    if provided != settings.api_key:
        raise unauthorized("Invalid API key")


# ---------------------------------------------------------------------------
# Non-streaming handler
# ---------------------------------------------------------------------------

async def _handle_non_streaming(request: AnthropicRequest) -> JSONResponse:
    model_tier = map_model(request.model)
    prompt = build_prompt(request)
    tool_block = inject_tools(request.tools)
    if tool_block:
        prompt = f"{prompt}\n\n{tool_block}"

    logger.debug("Running qodercli with tier=%s prompt_len=%d", model_tier, len(prompt))

    text_parts: list[str] = []
    try:
        async for line in run_qodercli(prompt, model_tier):
            # Prefer final result line; fall back to assistant lines if no result
            if line.type == "result" and line.subtype == "success":
                text_parts = []
                for item in line.message.content:
                    if item.type == "text":
                        text_parts.append(item.text)
            elif line.type == "assistant" and line.subtype == "message" and not text_parts:
                for item in line.message.content:
                    if item.type == "text":
                        text_parts.append(item.text)
    except QoderTimeoutError as exc:
        return timeout_error(str(exc))
    except Exception as exc:
        logger.exception("qodercli failed")
        return internal_error(f"qodercli error: {exc}")

    full_text = "".join(text_parts)
    remaining_text, tool_uses = parse_tool_calls(full_text)

    content_blocks: list[ResponseTextBlock | ResponseToolUseBlock] = []
    if remaining_text.strip():
        content_blocks.append(ResponseTextBlock(text=remaining_text))
    for tool in tool_uses:
        content_blocks.append(tool)

    response = AnthropicResponse(
        id=f"msg_{uuid.uuid4().hex[:12]}",
        content=content_blocks,
        model=request.model,
        stop_reason="end_turn",
        usage=Usage(
            input_tokens=len(prompt) // 4,
            output_tokens=len(full_text) // 4,
        ),
    )
    return JSONResponse(content=response.model_dump())


# ---------------------------------------------------------------------------
# Streaming handler
# ---------------------------------------------------------------------------

async def _stream_response(request: AnthropicRequest):
    model_tier = map_model(request.model)
    prompt = build_prompt(request)
    tool_block = inject_tools(request.tools)
    if tool_block:
        prompt = f"{prompt}\n\n{tool_block}"

    state = StreamState(model=request.model)

    # Anthropic SSE preamble
    yield sse_writer.message_start(
        state.message_id,
        request.model,
        usage_input_tokens=len(prompt) // 4,
    )

    try:
        async for line in run_qodercli(prompt, model_tier):
            if line.type == "assistant" and line.subtype == "message":
                text = ""
                for item in line.message.content:
                    if item.type == "text":
                        text += item.text
                if text:
                    for event_str in feed_text(state, text):
                        yield event_str
    except QoderTimeoutError:
        for event_str in finalize(state):
            yield event_str
        return
    except Exception as exc:
        logger.exception("Streaming qodercli failed")
        for event_str in finalize(state):
            yield event_str
        return

    for event_str in finalize(state):
        yield event_str


# ---------------------------------------------------------------------------
# Route
# ---------------------------------------------------------------------------

@router.post("/v1/messages", response_model=None)
async def messages(
    request: AnthropicRequest,
    _: Annotated[None, Depends(_verify_api_key)],
) -> JSONResponse | StreamingResponse:
    if request.stream:
        return StreamingResponse(
            _stream_response(request),
            media_type="text/event-stream",
        )
    return await _handle_non_streaming(request)
