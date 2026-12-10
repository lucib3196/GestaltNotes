from unittest.mock import create_autospec
from uuid import UUID, uuid4

import pytest
from pydantic import BaseModel
from sqlmodel import Session, SQLModel

from backend.adapters import Repository


class Record(SQLModel):
    id: UUID
    title: str
    content: str


class RecordUpdate(BaseModel):
    title: str | None = None
    content: str | None = None


@pytest.fixture
def session():
    return create_autospec(Session, instance=True)


@pytest.fixture
def repository(session):
    return Repository(session, Record)


@pytest.fixture
def record():
    return Record(id=uuid4(), title="Original", content="Keep this content")


def test_create_returns_refreshed_record_without_committing(
    repository, session, record
):
    assert repository.create(record) is record
    session.add.assert_called_once_with(record)
    session.flush.assert_called_once_with()
    session.refresh.assert_called_once_with(record)
    session.commit.assert_not_called()
    session.rollback.assert_not_called()


@pytest.mark.parametrize("found", [True, False])
def test_get_returns_session_result(repository, session, record, found):
    session.get.return_value = record if found else None
    assert repository.get(record.id) is session.get.return_value
    session.get.assert_called_once_with(Record, record.id)


@pytest.mark.parametrize("by_id", [False, True])
def test_partial_update_preserves_omitted_fields(repository, session, record, by_id):
    session.get.return_value = record
    update = RecordUpdate(title="Updated")
    saved = (
        repository.update_by_id(record.id, update)
        if by_id
        else repository.update(record, update)
    )
    assert saved is record
    assert record.title == "Updated"
    assert record.content == "Keep this content"
    session.flush.assert_called_once_with()
    session.refresh.assert_called_once_with(record)
    session.commit.assert_not_called()
    session.rollback.assert_not_called()


def test_update_missing_record_raises_lookup_error(repository, session):
    record_id = uuid4()
    session.get.return_value = None
    with pytest.raises(LookupError, match=f"Record {record_id} not found"):
        repository.update_by_id(record_id, RecordUpdate(title="Updated"))
    session.add.assert_not_called()
    session.flush.assert_not_called()
    session.commit.assert_not_called()


def test_delete_stages_removal_without_committing(repository, session, record):
    session.get.return_value = record
    assert repository.delete(record.id) is None
    session.delete.assert_called_once_with(record)
    session.flush.assert_called_once_with()
    session.commit.assert_not_called()
    session.rollback.assert_not_called()


def test_delete_missing_record_is_noop(repository, session):
    session.get.return_value = None
    assert repository.delete(uuid4()) is None
    session.delete.assert_not_called()
    session.flush.assert_not_called()
    session.commit.assert_not_called()
