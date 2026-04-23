"""Tests for API routes."""
from __future__ import annotations

from unittest.mock import AsyncMock, patch

import pytest

from qoder_api.services.qodercli import QoderTimeoutError


# ---------------------------------------------------------------------------
# /v1/messages/count_tokens
# ---------------------------------------------------------------------------

def test_count_tokens(client) -> None:
    resp = client.post("/v1/messages/count_tokens", json={
        "model": "claude-3-opus",
        "messages": [{"role": "user", "content": "Hello world"}],
    })
    assert resp.status_code == 200
    data = resp.json()
    assert data["input_tokens"] > 0


# ---------------------------------------------------------------------------
# /v1/messages (non-streaming)
# ---------------------------------------------------------------------------

def _make_qoder_line(text: str = ""):
    from qoder_api.models.qoder_types import QoderLine, QoderMessage, QoderContentItem
    return QoderLine(
        type="assistant",
        subtype="message",
        message=QoderMessage(
            content=[QoderContentItem(type="text", text=text)],
        ),
    )


@pytest.fixture
def mock_qodercli():
    """Patch run_qodercli to yield synthetic lines."""
    with patch("qoder_api.routes.messages.run_qodercli") as m:
        async def _fake(*args, **kwargs):
            yield _make_qoder_line("Hello from qoder")
        m.side_effect = _fake
        yield m


def test_messages_non_streaming(client, mock_qodercli) -> None:
    resp = client.post("/v1/messages", json={
        "model": "claude-3-opus",
        "messages": [{"role": "user", "content": "Hi"}],
        "stream": False,
    })
    assert resp.status_code == 200
    data = resp.json()
    assert data["type"] == "message"
    assert data["role"] == "assistant"
    assert data["model"] == "claude-3-opus"
    assert len(data["content"]) == 1
    assert data["content"][0]["type"] == "text"
    assert "Hello from qoder" in data["content"][0]["text"]


def test_messages_with_tool_call(client, mock_qodercli) -> None:
    from qoder_api.models.qoder_types import QoderLine, QoderMessage, QoderContentItem

    async def _fake(*args, **kwargs):
        yield QoderLine(
            type="assistant",
            subtype="message",
            message=QoderMessage(
                content=[QoderContentItem(
                    type="function",
                    id="toolu_abc",
                    name="bash",
                    input='{"command": "ls"}',
                )],
            ),
        )

    mock_qodercli.side_effect = _fake

    resp = client.post("/v1/messages", json={
        "model": "claude-3-opus",
        "messages": [{"role": "user", "content": "List files"}],
        "tools": [{"name": "bash", "description": "Run shell"}],
        "stream": False,
    })
    assert resp.status_code == 200
    data = resp.json()
    assert any(block["type"] == "tool_use" for block in data["content"])
    tool_block = next(b for b in data["content"] if b["type"] == "tool_use")
    assert tool_block["name"] == "bash"


# ---------------------------------------------------------------------------
# /v1/messages (streaming)
# ---------------------------------------------------------------------------

def test_messages_streaming(client, mock_qodercli) -> None:
    resp = client.post("/v1/messages", json={
        "model": "claude-3-opus",
        "messages": [{"role": "user", "content": "Hi"}],
        "stream": True,
    })
    assert resp.status_code == 200
    body = resp.text
    assert "event: message_start" in body
    assert "event: content_block_start" in body
    assert "event: content_block_delta" in body
    assert "event: content_block_stop" in body
    assert "event: message_stop" in body


# ---------------------------------------------------------------------------
# Auth
# ---------------------------------------------------------------------------

def test_messages_no_auth_when_unconfigured(client, mock_qodercli) -> None:
    resp = client.post("/v1/messages", json={
        "model": "claude-3-opus",
        "messages": [{"role": "user", "content": "Hi"}],
        "stream": False,
    })
    assert resp.status_code == 200


# ---------------------------------------------------------------------------
# Error handling
# ---------------------------------------------------------------------------

def test_messages_timeout(client) -> None:
    with patch("qoder_api.routes.messages.run_qodercli") as m:
        async def _timeout_gen(*args, **kwargs):
            raise QoderTimeoutError("timed out")
            yield  # make it an async generator
        m.side_effect = _timeout_gen

        resp = client.post("/v1/messages", json={
            "model": "claude-3-opus",
            "messages": [{"role": "user", "content": "Hi"}],
            "stream": False,
        })
        assert resp.status_code == 504
        assert "timed out" in resp.json()["error"]["message"]
