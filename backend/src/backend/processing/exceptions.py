from celery.exceptions import Ignore


class LectureProcessingError(Exception):
    """Base error for lecture-processing operations."""


class LectureProcessingNoteNotFoundError(LectureProcessingError, LookupError):
    """The note does not exist in the requested course."""


class LectureProcessingRunNotFoundError(LectureProcessingError, LookupError):
    """The run does not exist for the requested note."""


class LectureAlreadyProcessedError(LectureProcessingError):
    """The note already has a successful processing run."""


class LectureProcessingInProgressError(LectureProcessingError):
    """The note already has a queued, running, or retrying run."""


class ProcessingConflict(ValueError):
    """Another job or an unresolved writer prevents this operation."""


class RunStopped(Ignore):
    """This queued delivery no longer has permission to mutate the note."""
