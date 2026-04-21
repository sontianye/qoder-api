"""Stub token-count endpoint for Claude Code compatibility."""
from __future__ import annotations

from fastapi import APIRouter

from qoder_api.models.anthropic_types import CountTokensRequest

router = APIRouter()


@router.post("/v1/messages/count_tokens")
async def count_tokens(request: CountTokensRequest) -> dict:
    """Rough token estimation (characters / 4)."""
    total_chars = 0
    for msg in request.messages:
        content = msg.content
        if isinstance(content, str):
            total_chars += len(content)
        else:
            for block in content:
                total_chars += len(str(block.model_dump()))
    estimated = max(1, total_chars // 4)
    return {"input_tokens": estimated}
