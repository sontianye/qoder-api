"""Async subprocess wrapper for qodercli."""
from __future__ import annotations

import asyncio
import logging
import os
from collections.abc import AsyncIterator

from qoder_api.config import settings
from qoder_api.models.qoder_types import QoderLine, parse_ndjson_line

logger = logging.getLogger(__name__)


class QoderTimeoutError(TimeoutError):
    """Raised when qodercli subprocess exceeds the configured timeout."""


async def run_qodercli(
    prompt: str,
    model_tier: str,
    timeout: float | None = None,
) -> AsyncIterator[QoderLine]:
    """Run qodercli as an async subprocess and yield parsed NDJSON lines.

    Args:
        prompt: The flat prompt text written to stdin.
        model_tier: The qodercli model tier (e.g. "auto", "ultimate").
        timeout: Max seconds to wait for the process.  Defaults to
                 ``settings.qoder_timeout``.
    """
    if timeout is None:
        timeout = settings.qoder_timeout

    cmd = [
        settings.qodercli_path,
        "-p", prompt,
        "-f", "stream-json",
        "--model", model_tier,
        "-q",
    ]

    env = {**os.environ, "QODER_PERSONAL_ACCESS_TOKEN": settings.qoder_pat}

    logger.debug("Starting qodercli: %s", " ".join(cmd[:4]) + " ...")

    proc = await asyncio.create_subprocess_exec(
        *cmd,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
        env=env,
    )

    try:
        async with asyncio.timeout(timeout):
            assert proc.stdout is not None
            async for raw_line in proc.stdout:
                line = raw_line.decode("utf-8").strip()
                if not line:
                    continue
                parsed = parse_ndjson_line(line)
                if parsed is not None:
                    yield parsed
    except TimeoutError:
        logger.warning("qodercli timed out after %s seconds — killing process", timeout)
        proc.kill()
        raise QoderTimeoutError(f"qodercli timeout after {timeout}s")
    finally:
        # Drain stderr for debugging
        if proc.stderr is not None:
            stderr_data = await proc.stderr.read()
            if stderr_data:
                logger.debug("qodercli stderr: %s", stderr_data.decode("utf-8", errors="replace").strip())
        await proc.wait()
        logger.debug("qodercli exited with code %s", proc.returncode)
