from collections.abc import Sequence
from uuid import UUID

from sqlmodel import Session, col, select

from backend.adapters.repository import Repository
from backend.agents.models import AgentConfiguration, AgentConfigurationUpdate


class AgentConfigurationRepo(Repository[AgentConfiguration, AgentConfigurationUpdate]):
    """Persist agent configurations within a caller-owned transaction."""

    def __init__(self, session: Session) -> None:
        super().__init__(session, AgentConfiguration)

    async def list_by_owner(self, owner_id: UUID) -> Sequence[AgentConfiguration]:
        statement = (
            select(AgentConfiguration)
            .where(col(AgentConfiguration.owner_id) == owner_id)
            .order_by(
                col(AgentConfiguration.created_at).desc(),
                col(AgentConfiguration.id),
            )
        )
        return self._session.exec(statement).all()
