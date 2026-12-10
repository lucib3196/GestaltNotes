from datetime import timedelta, timezone
from uuid import uuid4

import pytest

from backend.processing.models import (
    ProcessingRun,
    ProcessingStage,
    ProcessingStatus,
)
from backend.processing.service.processing_service import (
    ProcessingRunService,
)


@pytest.mark.parametrize("minutes", [-480, 330])
@pytest.mark.parametrize("future", [False, True])
def test_in_memory_deadline_offsets_are_compared_as_instants(
    frozen_time, minutes, future
):
    deadline = (frozen_time.value + timedelta(minutes=1 if future else -1)).astimezone(
        timezone(timedelta(minutes=minutes))
    )
    run = ProcessingRun(
        celery_task_id=uuid4(),
        task_type="generic_test",
        status=ProcessingStatus.PENDING,
        stage=ProcessingStage.VALIDATING,
        write_safe_after=deadline,
    )
    assert ProcessingRunService.write_unresolved(run) is future
