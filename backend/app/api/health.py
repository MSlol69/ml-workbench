"""Expose the API process health check."""

from typing import Literal, TypedDict

from fastapi import APIRouter

router = APIRouter()


class HealthResponse(TypedDict):
    """Describe the successful response from the health endpoint.

    Attributes:
        status: Process status reported when the API answers the request.
    """

    status: Literal["ok"]


@router.get("/health")
async def get_health() -> HealthResponse:
    """Report that the API process can respond to requests.

    Returns:
        The API process health status.
    """
    return {"status": "ok"}
