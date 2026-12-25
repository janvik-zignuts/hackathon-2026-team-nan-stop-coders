from typing import Annotated, Any, Generic, TypeVar

from fastapi import Query
from pydantic import BaseModel, Field
from sqlalchemy import Select, func, select
from sqlalchemy.ext.asyncio import AsyncSession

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


async def fetch_page(
    session: AsyncSession, query: Select[Any], page: PaginationParams
) -> tuple[list[Any], int]:
    """Return one page of rows, and the number of rows on all pages."""
    total = await session.scalar(
        select(func.count()).select_from(query.order_by(None).subquery())
    )
    rows = await session.execute(
        query.limit(page.page_size).offset((page.page - 1) * page.page_size)
    )
    return list(rows), total or 0
