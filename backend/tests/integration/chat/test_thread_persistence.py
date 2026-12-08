from unittest.mock import AsyncMock, MagicMock

import pytest

from backend.chat import (
    ThreadService,
)
from backend.chat.model import Thread


@pytest.mark.asyncio
@pytest.mark.parametrize("remote_fails", [False, True])
async def test_delete_sql_rows_and_restore_on_failure(db_session, remote_fails):
    from backend.accounts.models import User
    from backend.chat import ThreadClientDeleteError
    from backend.chat.model import Message

    user = User(email="delete-test@example.com")
    db_session.add(user)
    db_session.commit()
    thread = Thread(user_id=user.id, title="Delete me")
    db_session.add(thread)
    db_session.commit()
    thread_id = thread.id
    message = Message(thread_id=thread_id, role="user", content="Hello")
    db_session.add(message)
    db_session.commit()
    message_id = message.id
    client = MagicMock()

    async def remote_delete(_thread_id):
        assert db_session.get(Thread, thread_id) is None
        assert db_session.get(Message, message_id) is None
        if remote_fails:
            raise RuntimeError("offline")

    client.threads.delete = AsyncMock(side_effect=remote_delete)
    service = ThreadService(db_session, client)
    if remote_fails:
        with pytest.raises(ThreadClientDeleteError):
            await service.delete_thread(user.id, thread_id)
    else:
        await service.delete_thread(user.id, thread_id)
    assert (db_session.get(Thread, thread_id) is not None) == remote_fails
    assert (db_session.get(Message, message_id) is not None) == remote_fails
