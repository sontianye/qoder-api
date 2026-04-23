"""Tests for concurrency service."""
from __future__ import annotations

import pytest

from qoder_api.services.concurrency import get_qodercli_semaphore


def test_semaphore_creation():
    """Test that semaphore is created with default settings."""
    sem = get_qodercli_semaphore()
    assert sem is not None
    assert sem._value == 10  # Default max_concurrent_requests


def test_semaphore_singleton():
    """Test that same semaphore instance is returned."""
    sem1 = get_qodercli_semaphore()
    sem2 = get_qodercli_semaphore()
    assert sem1 is sem2


@pytest.mark.asyncio
async def test_semaphore_acquire_release():
    """Test acquiring and releasing semaphore slots."""
    sem = get_qodercli_semaphore()

    # Acquire all slots
    acquired = []
    for i in range(10):
        await sem.acquire()
        acquired.append(i)

    assert sem._value == 0
    assert sem.locked()

    # Release all
    for _ in acquired:
        sem.release()

    assert sem._value == 10
