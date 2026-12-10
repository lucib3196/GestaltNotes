import pytest

from backend.agents.service.vectorstore_service import VectorStoreService


@pytest.mark.parametrize(
    ("raw_name", "expected"),
    [
        ("Biology Notes", "biology_notes"),
        ("Café Study Guide", "cafe_study_guide"),
        ("123 Notes", "collection_123_notes"),
    ],
)
def test_normalize_name(raw_name, expected):
    assert VectorStoreService.normalize_name(raw_name) == expected
