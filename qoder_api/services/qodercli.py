"""Async subprocess wrapper for qodercli with stream-json support."""
from __future__ import annotations

import asyncio
import json
import logging
import os
from collections.abc import AsyncIterator
from collections.abc import Mapping

from qoder_api.config import settings
from qoder_api.models.qoder_types import QoderLine, parse_ndjson_line

logger = logging.getLogger(__name__)


class QoderTimeoutError(TimeoutError):
    """Raised when qodercli subprocess exceeds the configured timeout."""


async def run_qodercli(
    messages: list[Mapping],
    model_tier: str,
    timeout: float | None = None,
) -> AsyncIterator[QoderLine]:
    """Run qodercli with stream-json input via stdin.

    Args:
        messages: List of message dicts for NDJSON input.
        model_tier: The qodercli model tier (e.g. "auto", "ultimate").
        timeout: Max seconds to wait for the process. Defaults to
                 settings.qoder_timeout.
    """
    if timeout is None:
        timeout = settings.qoder_timeout

    # Build command with security flags
    cmd = [
        settings.qodercli_path,
        "--input-format", "stream-json",
        "--output-format", "stream-json",
        "--model", model_tier,
        "--max-turns", str(settings.max_turns),
        "-q",
    ]

    # Add disallowed tools for security
    if settings.disallowed_tools:
        disallowed = ",".join(settings.disallowed_tools)
        cmd.extend(["--disallowed-tools", disallowed])

    env = {**os.environ, "QODER_PERSONAL_ACCESS_TOKEN": settings.qoder_pat}

    logger.debug("Starting qodercli: %s", " ".join(cmd[:4]) + " ...")

    proc = await asyncio.create_subprocess_exec(
        *cmd,
        stdin=asyncio.subprocess.PIPE,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
        env=env,
    )

    try:
        # Write messages to stdin as NDJSON
        assert proc.stdin is not None
        for msg in messages:
            line = json.dumps(msg, ensure_ascii=False)
            proc.stdin.write(line.encode("utf-8"))
            proc.stdin.write(b"\n")
        await proc.stdin.drain()
        proc.stdin.close()

        # Read output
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
