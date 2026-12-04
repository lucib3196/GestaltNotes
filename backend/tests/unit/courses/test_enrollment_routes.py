from unittest.mock import AsyncMock
from uuid import uuid4

import pytest
from fastapi import HTTPException

from backend.accounts.exceptions import UserNotFoundError
from backend.courses.exceptions import CourseOwnershipError
from backend.web.courses.enrollments import (
    enroll_student_by_educator,
    get_enrollment_summary,
)


async def test_enrollment_missing_user_maps_to_404():
    service = AsyncMock()
    service.enroll_student_by_id.side_effect = UserNotFoundError()
    with pytest.raises(HTTPException) as exc:
        await enroll_student_by_educator(service, object(), uuid4(), uuid4())
    assert exc.value.status_code == 404


async def test_enrollment_summary_checks_ownership():
    service = AsyncMock()
    service.get_enrollment_summary_by_id.side_effect = CourseOwnershipError("Not owner")
    with pytest.raises(HTTPException) as exc:
        await get_enrollment_summary(service, object(), uuid4())
    assert exc.value.status_code == 403
