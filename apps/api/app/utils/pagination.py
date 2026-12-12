"""Pagination primitives for future list endpoints."""

from dataclasses import dataclass
from typing import Annotated

from fastapi import Query


@dataclass(frozen=True, slots=True)
class PageParams:
    """Validated offset pagination parameters."""

    limit: int
    offset: int


def get_page_params(
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> PageParams:
    """Provide validated pagination parameters as a dependency."""
    return PageParams(limit=limit, offset=offset)
