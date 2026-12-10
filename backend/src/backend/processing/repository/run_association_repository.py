from abc import ABC, abstractmethod
from typing import Protocol
from uuid import UUID

from sqlmodel import Session, SQLModel

from backend.processing.models import ProcessingRun


class RunAssociation(Protocol):
    """A link between a processing run and its target."""

    run_id: UUID


class RunAssociationRepository[TargetT: SQLModel](ABC):
    """Persistence contract for associations between runs and one target type."""

    def __init__(self, session: Session) -> None:
        self._session = session

    @abstractmethod
    def link(self, run_id: UUID, target_id: UUID) -> RunAssociation:
        """Stage a run-to-target association in the current transaction."""
        raise NotImplementedError

    @abstractmethod
    def get_association(self, run_id: UUID, target_id: UUID) -> RunAssociation | None:
        """Return the association if the run belongs to this target."""
        raise NotImplementedError

    @abstractmethod
    def get_target(self, target_id: UUID) -> TargetT | None:
        """Return the target being processed, or None if absent."""
        raise NotImplementedError

    @abstractmethod
    def get_by_run_id(self, run_id: UUID) -> ProcessingRun | None:
        """Return the associated processing run, or None if absent."""
        raise NotImplementedError

    @abstractmethod
    def get_latest(self, target_id: UUID) -> ProcessingRun | None:
        """Return the target's latest processing run, or None if none exists."""
        raise NotImplementedError

    @abstractmethod
    def get_active(self, target_id: UUID) -> ProcessingRun | None:
        """Query for an active run belonging to this target, or None."""
        raise NotImplementedError

    @property
    @abstractmethod
    def name(self) -> str:
        """Return the target type's display name."""
        raise NotImplementedError
