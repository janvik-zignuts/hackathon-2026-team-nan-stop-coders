import uuid
from typing import Any, Generic, TypeVar

from pydantic import BaseModel, Field, GetCoreSchemaHandler
from pydantic_core import core_schema

T = TypeVar("T")


class ApiResponse(BaseModel, Generic[T]):
    status_code: int = Field(description="Same as the HTTP status")
    message: str = Field(description="Clear text that can be shown to the user")
    data: T = Field(description="The result; an empty object when there is none")


class EmptyData(BaseModel):
    pass


def success(message: str, data: T, status_code: int = 200) -> ApiResponse[T]:
    return ApiResponse(status_code=status_code, message=message, data=data)


def error_responses(descriptions: dict[int, str]) -> dict[int | str, dict[str, Any]]:
    """OpenAPI entries for the errors an endpoint can return."""
    return {
        status_code: {"model": ApiResponse[dict], "description": description}
        for status_code, description in descriptions.items()
    }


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
