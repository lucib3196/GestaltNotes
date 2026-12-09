from enum import StrEnum
from typing import Protocol, TypeVar
from uuid import UUID

from pydantic import BaseModel

ResourceT = TypeVar("ResourceT", bound=BaseModel)


class Actor(Protocol):
    id: UUID


ActorT = TypeVar("ActorT", bound=Actor)

ActionT = TypeVar("ActionT", bound=StrEnum)
