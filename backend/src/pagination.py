from typing import Annotated, Generic, TypeVar

from fastapi import Query
from pydantic import BaseModel, Field

T = TypeVar("T")

MAX_PAGE_SIZE = 100


class PaginationParams(BaseModel):
    page: int = 1
    page_size: int = 20


def pagination_params(
    page: Annotated[int, Query(ge=1, description="Page number, starting at 1")] = 1,
    page_size: Annotated[
        int, Query(ge=1, le=MAX_PAGE_SIZE, description="Results per page")
    ] = 20,
) -> PaginationParams:
    return PaginationParams(page=page, page_size=page_size)


class PaginatedData(BaseModel, Generic[T]):
    items: list[T] = Field(description="Results on this page")
    total: int = Field(description="Number of results on all pages")
    page: int = Field(description="Page number, starting at 1")
    page_size: int = Field(description="Most results on one page")
