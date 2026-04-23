"""Tests for function_parser service."""
from __future__ import annotations

import pytest

from qoder_api.models.qoder_types import QoderContentItem
from qoder_api.services.function_parser import parse_function_item, extract_function_calls


def test_parse_function_item():
    """Test parsing valid function item."""
    item = QoderContentItem(
        type="function",
        name="bash",
        input='{"command": "ls"}',
    )

    tool_call = parse_function_item(item)
    assert tool_call is not None
    assert tool_call.name == "bash"
    assert tool_call.input == {"command": "ls"}


def test_parse_function_item_invalid_json():
    """Test parsing function item with invalid JSON."""
    item = QoderContentItem(
        type="function",
        name="bash",
        input="{invalid json",
    )

    tool_call = parse_function_item(item)
    assert tool_call is not None  # Should still return, with empty input
    assert tool_call.input == {}


def test_parse_function_item_missing_name():
    """Test parsing function item without name."""
    item = QoderContentItem(
        type="function",
        name="",
        input='{"command": "ls"}',
    )

    tool_call = parse_function_item(item)
    assert tool_call is None


def test_parse_function_item_non_function():
    """Test parsing non-function item."""
    item = QoderContentItem(
        type="text",
        text="Hello",
    )

    tool_call = parse_function_item(item)
    assert tool_call is None


def test_extract_function_calls():
    """Test extracting multiple function calls."""
    items = [
        QoderContentItem(type="text", text="Hello"),
        QoderContentItem(type="function", name="bash", input='{"command": "ls"}'),
        QoderContentItem(type="function", name="read", input='{"path": "file.txt"}'),
    ]

    calls = extract_function_calls(items)
    assert len(calls) == 2
    assert calls[0].name == "bash"
    assert calls[1].name == "read"


def test_extract_function_calls_empty():
    """Test extracting from empty list."""
    calls = extract_function_calls([])
    assert len(calls) == 0


def test_extract_function_calls_no_functions():
    """Test extracting when no functions present."""
    items = [
        QoderContentItem(type="text", text="Hello"),
        QoderContentItem(type="text", text="World"),
    ]

    calls = extract_function_calls(items)
    assert len(calls) == 0
