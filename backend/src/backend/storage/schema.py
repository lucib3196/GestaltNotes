from uuid import UUID

from pydantic import BaseModel
from pydantic import Field as PydanticField


class FileUpload(BaseModel):
    filename: str
    data: bytes
    content_type: str | None = None


class FileUploadRead(BaseModel):
    id: UUID
    filename: str
    content_type: str | None = None
    size_bytes: int | None = None


class FileUpdate(BaseModel):
    content_type: str | None = None
    size_bytes: int | None = PydanticField(default=None, ge=0)
