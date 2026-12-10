"""SQLite storage and deterministic lock replacement for processing service tests."""

from collections.abc import Generator
from contextlib import contextmanager
from uuid import UUID

import pytest
from sqlalchemy import event
from sqlmodel import SQLModel, create_engine

from backend.processing.exceptions import ProcessingConflict
from backend.processing.service.processing_service import ProcessingRunService


class ProcessingLock:
    """Model non-reentrant contention without claiming PostgreSQL lock coverage."""

    def __init__(self) -> None:
        self.held: set[UUID] = set()

    @contextmanager
    def hold(self, target_id: UUID) -> Generator[None]:
        if target_id in self.held:
            raise ProcessingConflict("The test target is already locked")
        self.held.add(target_id)
        try:
            yield
        finally:
            self.held.remove(target_id)


@pytest.fixture
def processing_lock(monkeypatch):
    lock = ProcessingLock()
    monkeypatch.setattr(
        ProcessingRunService, "_lock", lambda _service, target_id: lock.hold(target_id)
    )
    return lock


@pytest.fixture
def test_engine(tmp_path):
    """Override the shared fixture with independent physical SQLite connections."""
    engine = create_engine(f"sqlite:///{tmp_path / 'processing.sqlite3'}")

    @event.listens_for(engine, "connect")
    def enable_foreign_keys(connection, _record):
        connection.execute("PRAGMA foreign_keys=ON")

    try:
        SQLModel.metadata.create_all(engine)
        yield engine
    finally:
        engine.dispose()
