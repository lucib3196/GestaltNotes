import pytest
from pydantic import ValidationError

from backend.courses.models import (
    CourseNoteUpdate,
)


@pytest.mark.parametrize("field", ["title", "resource_type"])
def test_explicit_null_update_rejected(field):
    with pytest.raises(ValidationError):
        CourseNoteUpdate.model_validate({field: None})
    assert CourseNoteUpdate().model_dump(exclude_unset=True) == {}
