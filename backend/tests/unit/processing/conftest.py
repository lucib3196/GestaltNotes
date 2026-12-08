from datetime import UTC, datetime
from types import SimpleNamespace

import pytest

from backend.processing.repository.processing_run_repository import (
    ProcessingRunRepository,
)
from backend.processing.service import processing_service
from backend.processing.service.processing_service import ProcessingRunService
from tests.support.processing import (
    processing_lock as processing_lock_fixture,
)
from tests.support.processing import (
    test_engine as file_engine_fixture,
)
from tests.unit.processing.fakes import FakeAssociation, ProcessingTestTarget

processing_lock = processing_lock_fixture
test_engine = file_engine_fixture


@pytest.fixture
def target(db_session):
    record = ProcessingTestTarget()
    db_session.add(record)
    db_session.commit()
    return record


@pytest.fixture
def association(db_session):
    return FakeAssociation(db_session)


@pytest.fixture
def service(db_session, association, processing_lock):
    return ProcessingRunService(
        db_session, ProcessingRunRepository(db_session), association
    )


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
