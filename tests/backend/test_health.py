from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient

from backend.app.main import app


@pytest.fixture
def client() -> Iterator[TestClient]:
    """Provide an in-process client for the application.

    Yields:
        A client bound to the FastAPI app.
    """
    with TestClient(app) as test_client:
        yield test_client


def test_health_returns_json_status(client: TestClient) -> None:
    """Verify the F-003 health endpoint returns the documented JSON response.

    Args:
        client: In-process HTTP client for the application.
    """
    response = client.get("/api/health")

    assert response.status_code == 200
    assert response.headers["content-type"].split(";", 1)[0] == "application/json"
    assert response.json() == {"status": "ok"}


def test_health_rejects_post(client: TestClient) -> None:
    """Verify the F-003 health endpoint rejects an unsupported HTTP method.

    Args:
        client: In-process HTTP client for the application.
    """
    response = client.post("/api/health")

    assert response.status_code == 405
