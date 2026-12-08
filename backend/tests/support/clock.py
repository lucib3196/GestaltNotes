"""A deterministic clock shared by isolated and database-backed processing tests."""

from datetime import UTC, datetime
from types import SimpleNamespace

import pytest

from backend.processing.service import processing_service


@pytest.fixture
def frozen_time(monkeypatch):
    clock = SimpleNamespace(value=datetime(2030, 1, 1, 12, tzinfo=UTC))

    class FixedDatetime(datetime):
        @classmethod
        def now(cls, tz=None):
            return (
                clock.value.astimezone(tz)
                if tz is not None
                else clock.value.replace(tzinfo=None)
            )

    monkeypatch.setattr(processing_service, "datetime", FixedDatetime)
    return clock
