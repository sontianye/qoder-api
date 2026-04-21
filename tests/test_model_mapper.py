"""Tests for model_mapper."""
from __future__ import annotations

import pytest

from qoder_api.services.model_mapper import map_model


@pytest.mark.parametrize(
    "model,expected",
    [
        ("claude-opus-4-5", "ultimate"),
        ("claude-opus-4-20250514", "ultimate"),
        ("claude-3-opus-20240229", "ultimate"),
        ("claude-sonnet-4-5", "performance"),
        ("claude-sonnet-4-20250514", "performance"),
        ("claude-3-7-sonnet-20250219", "performance"),
        ("claude-3-5-sonnet-20241022", "auto"),
        ("claude-3-5-sonnet-20240620", "auto"),
        ("claude-3-sonnet-20240229", "auto"),
        ("claude-3-5-haiku-20241022", "efficient"),
        ("claude-3-haiku-20240307", "efficient"),
        # Native tiers pass through
        ("auto", "auto"),
        ("ultimate", "ultimate"),
        ("performance", "performance"),
        ("efficient", "efficient"),
        ("lite", "lite"),
        # Heuristic matching
        ("claude-opus-latest", "ultimate"),
        ("claude-sonnet-4-latest", "performance"),
        ("claude-haiku-latest", "efficient"),
    ],
)
def test_map_model(model: str, expected: str) -> None:
    assert map_model(model) == expected


def test_map_model_unknown_fallback(monkeypatch) -> None:
    monkeypatch.setattr("qoder_api.config.settings.default_model_tier", "auto")
    assert map_model("some-unknown-model") == "auto"
