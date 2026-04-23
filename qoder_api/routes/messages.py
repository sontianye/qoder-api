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
from qoder_api.services.stream_json_builder import build_stream_json
from qoder_api.services.function_parser import parse_function_item, extract_function_calls
from qoder_api.services.qodercli import QoderTimeoutError, run_qodercli
from qoder_api.streaming.state_machine import StreamState, feed_text, feed_function, finalize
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
    messages = build_stream_json(request)

    logger.debug("Running qodercli with tier=%s messages=%d", model_tier, len(messages))

    text_parts: list[str] = []
    tool_uses: list[ResponseToolUseBlock] = []

    try:
        async for line in run_qodercli(messages, model_tier):
            # Collect text and functions from assistant messages
            if line.type == "assistant" and line.subtype == "message":
                for item in line.message.content:
                    if item.type == "text":
                        text_parts.append(item.text)
                    elif item.type == "function":
                        tool_call = parse_function_item(item)
                        if tool_call:
                            tool_uses.append(tool_call)
            # Result line shouldn't override assistant content
            elif line.type == "result" and line.subtype == "success":
                if not text_parts and not tool_uses:  # Only use result if no assistant content
                    for item in line.message.content:
                        if item.type == "text":
                            text_parts.append(item.text)
                        elif item.type == "function":
                            tool_call = parse_function_item(item)
                            if tool_call:
                                tool_uses.append(tool_call)
    except QoderTimeoutError as exc:
        return timeout_error(str(exc))
    except Exception as exc:
        logger.exception("qodercli failed")
        return internal_error(f"qodercli error: {exc}")

    # Build response content
    content_blocks: list[ResponseTextBlock | ResponseToolUseBlock] = []
    full_text = "".join(text_parts)
    if full_text.strip():
        content_blocks.append(ResponseTextBlock(text=full_text))
    for tool in tool_uses:
        content_blocks.append(tool)

    # Calculate usage (rough estimate)
    input_tokens = sum(len(str(m)) for m in messages) // 4
    output_tokens = (len(full_text) + sum(len(str(t.input)) for t in tool_uses)) // 4

    response = AnthropicResponse(
        id=f"msg_{uuid.uuid4().hex[:12]}",
        content=content_blocks,
        model=request.model,
        stop_reason="end_turn",
        usage=Usage(
            input_tokens=input_tokens,
            output_tokens=output_tokens,
        ),
    )
    return JSONResponse(content=response.model_dump())


# ---------------------------------------------------------------------------
# Streaming handler
# ---------------------------------------------------------------------------

async def _stream_response(request: AnthropicRequest):
    model_tier = map_model(request.model)
    messages = build_stream_json(request)

    state = StreamState(model=request.model)

    # Estimate input tokens
    input_tokens = sum(len(str(m)) for m in messages) // 4

    # Anthropic SSE preamble
    yield sse_writer.message_start(
        state.message_id,
        request.model,
        usage_input_tokens=input_tokens,
    )

    try:
        async for line in run_qodercli(messages, model_tier):
            if line.type == "assistant" and line.subtype == "message":
                for item in line.message.content:
                    if item.type == "text":
                        for event_str in feed_text(state, item.text):
                            yield event_str
                    elif item.type == "function":
                        for event_str in feed_function(state, item):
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
