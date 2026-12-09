from pydantic import BaseModel


class AccessDecision(BaseModel):
    """The outcome of an authorization check."""

    access: bool
    message: str | None = None
