import uuid
from typing import Generic, TypeVar

from pydantic import BaseModel, GetCoreSchemaHandler
from pydantic_core import core_schema

T = TypeVar("T")


class ApiResponse(BaseModel, Generic[T]):
    status_code: int
    message: str
    data: T


class IdStr(str):
    """A canonical 36-character UUID string.

    Accepts uppercase or unhyphenated input and normalises it to the
    lowercase, hyphenated form stored in the database.
    """

    @classmethod
    def __get_pydantic_core_schema__(
        cls, source_type: type, handler: GetCoreSchemaHandler
    ) -> core_schema.CoreSchema:
        return core_schema.no_info_after_validator_function(cls._validate, core_schema.str_schema())

    @staticmethod
    def _validate(value: str) -> str:
        cleaned = value.strip().lower().replace("-", "")
        try:
            return str(uuid.UUID(cleaned))
        except ValueError as exc:
            raise ValueError("Must be a valid UUID.") from exc
