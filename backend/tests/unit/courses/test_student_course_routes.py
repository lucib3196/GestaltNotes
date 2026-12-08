from unittest.mock import AsyncMock
from uuid import uuid4

import pytest
from authorization import AccessDeniedError
from backend.courses.exceptions import CourseNotFoundError
from backend.web.courses.student_courses import (
    get_enrolled_course,
    list_enrolled_courses,
)
from fastapi import HTTPException


async def test_student_course_list_uses_enrolled_service():
    student = object()
    course = object()
    service = AsyncMock()
    service.list_enrolled_courses.return_value = [course]

    assert await list_enrolled_courses(student, service) == [course]
    service.list_enrolled_courses.assert_awaited_once_with(student)


@pytest.mark.parametrize(
    ("error", "status"),
    [(AccessDeniedError("Not enrolled"), 403), (CourseNotFoundError(), 404)],
)
async def test_student_course_read_maps_access_errors(error, status):
    service = AsyncMock()
    service.get_course.side_effect = error

    with pytest.raises(HTTPException) as exc:
        await get_enrolled_course(uuid4(), object(), service)

    assert exc.value.status_code == status
