from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from src.files.constants import FileKind


class FileRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    kind: FileKind
    filename: str
    mime_type: str
    size: int = Field(description="Size in bytes")
    created_at: datetime


class FileLink(BaseModel):
    url: str = Field(description="Downloads the file. Do not save it: it stops working")
    expires_at: datetime
