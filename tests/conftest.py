"""Shared pytest fixtures."""
from __future__ import annotations

import pytest

from qoder_api.main import create_app


@pytest.fixture
def app():
    return create_app()


@pytest.fixture
def client(app):
    from fastapi.testclient import TestClient
    return TestClient(app)
