class PromptServiceError(Exception):
    """A prompt persistence operation failed."""


class PromptNotFoundError(PromptServiceError, LookupError):
    """The requested prompt does not exist."""
