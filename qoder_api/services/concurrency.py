"""Concurrency control for qodercli subprocesses."""
from __future__ import annotations

import asyncio

from qoder_api.config import settings

# Global semaphore for limiting concurrent qodercli calls
_qodercli_semaphore: asyncio.Semaphore | None = None


def get_qodercli_semaphore() -> asyncio.Semaphore:
    """Get or create the global concurrency semaphore."""
    global _qodercli_semaphore
    if _qodercli_semaphore is None:
        _qodercli_semaphore = asyncio.Semaphore(settings.max_concurrent_requests)
    return _qodercli_semaphore


async def run_qodercli_with_limit(coro):
    """Run a qodercli coroutine with concurrency limiting."""
    sem = get_qodercli_semaphore()
    async with sem:
        return await coro
