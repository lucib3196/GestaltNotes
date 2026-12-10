from collections.abc import Sequence
from uuid import UUID

from sqlmodel import Session, col, select

from backend.adapters.repository import Repository
from backend.agents.models import VectorStoreConfig, VectorStoreConfigUpdate


class VectorStoreConfigRepo(Repository[VectorStoreConfig, VectorStoreConfigUpdate]):
    """Persist vector-store settings within a caller-owned transaction."""

    def __init__(self, session: Session) -> None:
        super().__init__(session, VectorStoreConfig)

    async def list_by_owner(self, owner_id: UUID) -> Sequence[VectorStoreConfig]:
        statement = (
            select(VectorStoreConfig)
            .where(col(VectorStoreConfig.user_id) == owner_id)
            .order_by(
                col(VectorStoreConfig.created_at).desc(), col(VectorStoreConfig.id)
            )
        )
        return self._session.exec(statement).all()
