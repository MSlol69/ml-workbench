import asyncio
from collections.abc import AsyncIterator
from datetime import UTC, datetime
from uuid import UUID, uuid4

import httpx
import pytest
from fastapi.testclient import TestClient

from backend.app.api import datasets as dataset_api
from backend.app.core.dataset_store import DatasetStore
from backend.app.main import app

FILE_LIMIT = 10 * 1024 * 1024


@pytest.fixture(autouse=True)
def isolate_dataset_store(monkeypatch: pytest.MonkeyPatch) -> None:
    """Start each request test with an empty backend dataset inventory.

    Args:
        monkeypatch: Restores the application store after each test.
    """
    monkeypatch.setattr(dataset_api, "store", DatasetStore())


@pytest.fixture
def client() -> TestClient:
    """Provide an HTTP client for the dataset upload contract."""
    return TestClient(app)


def test_req001_returns_metadata_and_ten_source_rows(client: TestClient) -> None:
    """Return bounded source text in order and create a fresh UUID on each upload."""
    data = (
        '\ufeffcode,label,measurement\r\n'
        '0001,"a,b",\r\n'
        '0002,"two\r\nlines",Infinity\r\n'
        + '0003,class,9007199254740993\r\n' * 10
    ).encode()
    files = {"file": (r"C:\private\demo.CSV", data, "application/octet-stream")}

    response = client.post("/api/datasets", files=files)

    assert response.status_code == 201
    result = response.json()
    assert UUID(result["dataset_id"]).version == 4
    assert result["filename"] == "demo.CSV"
    assert result["row_count"] == 12
    assert result["column_count"] == 3
    assert result["columns"] == ["code", "label", "measurement"]
    assert result["preview"] == [
        ["0001", "a,b", None],
        ["0002", "two\r\nlines", "Infinity"],
        *[["0003", "class", "9007199254740993"]] * 8,
    ]
    assert client.post("/api/datasets", files=files).json()["dataset_id"] != result["dataset_id"]


@pytest.mark.parametrize(
    ("data", "detail"),
    [
        (b"", "header"),
        (b"a,b\n", "data row"),
        (b"a,a\n1,2\n", "unique"),
        (b"a, \n1,2\n", "header"),
        (b"a,b\n1\n", "fields"),
        (b"a,b\n1,2,3\n", "fields"),
        (b'a,b\n1,"PRIVATE_MARKER', "malformed"),
        (b"a,b\n1,\xff\n", "UTF-8"),
        (b"a,b\n1,\x00\n", "NUL"),
        (b"a" * 129 + b"\n1\n", "128"),
    ],
)
def test_req001_rejects_invalid_csv_safely(
    client: TestClient, data: bytes, detail: str
) -> None:
    """Report input errors without exposing raw cells or parser diagnostics."""
    response = client.post("/api/datasets", files={"file": ("demo.csv", data)})

    assert response.status_code == 422
    assert detail in response.json()["detail"]
    assert "PRIVATE_MARKER" not in response.text


@pytest.mark.parametrize(
    ("data", "detail"),
    [
        (b"a\n" + b"1\n" * 100_001, "100,000 samples"),
        (",".join(f"c{i}" for i in range(101)).encode() + b"\n", "100 columns"),
        (
            ",".join(f"c{i}" for i in range(100)).encode() + b"\n"
            + (b"1," * 99 + b"1\n") * 10_001,
            "1,000,000 data cells",
        ),
        (b"x" * (FILE_LIMIT + 1), "10 MiB"),
    ],
)
def test_req001_rejects_exceeded_csv_limits(
    client: TestClient, data: bytes, detail: str
) -> None:
    """Reject uploads over each content limit with HTTP 413."""
    response = client.post("/api/datasets", files={"file": ("demo.csv", data)})

    assert response.status_code == 413
    assert detail in response.json()["detail"]


def test_req001_accepts_exact_row_column_and_cell_limits(client: TestClient) -> None:
    """Keep resource limits inclusive for valid files."""
    one_column = client.post(
        "/api/datasets", files={"file": ("single.csv", b"a\n" + b"1\n" * 100_000)}
    )
    columns = ",".join(f"c{i}" for i in range(100)).encode()
    wide = client.post(
        "/api/datasets",
        files={"file": ("wide.csv", columns + b"\n" + (b"1," * 99 + b"1\n") * 10_000)},
    )

    assert one_column.status_code == 201
    assert one_column.json()["row_count"] == 100_000
    assert wide.status_code == 201
    assert wide.json()["column_count"] == 100
    assert wide.json()["row_count"] == 10_000


def test_req001_accepts_exact_file_limit_and_bounds_preview_cells(client: TestClient) -> None:
    """Accept a valid 10 MiB CSV and truncate only the display representation."""
    rows, remainder = divmod(FILE_LIMIT - len(b"a\n"), 1024)
    data = b"a\n" + (b"x" * 1023 + b"\n") * rows + b"x" * remainder

    response = client.post("/api/datasets", files={"file": ("demo.csv", data)})

    assert response.status_code == 201
    assert response.json()["preview"] == [["x" * 255 + "…"]] * 10


def test_req001_bounds_streamed_multipart_envelope(client: TestClient) -> None:
    """Count received bytes even when no Content-Length is supplied."""
    boundary = "demo-boundary"
    chunks = iter([
        b'--demo-boundary\r\nContent-Disposition: form-data; name="file"; filename="demo.csv"\r\n\r\n',
        b"x" * (FILE_LIMIT + 65536),
        b"\r\n--demo-boundary--\r\n",
    ])

    response = client.post(
        "/api/datasets",
        headers={"Content-Type": f"multipart/form-data; boundary={boundary}"},
        content=chunks,
    )

    assert response.status_code == 413
    assert "10 MiB" in response.json()["detail"]


def test_req001_rejects_wrong_upload_format_and_extra_parts(client: TestClient) -> None:
    """Require one CSV file part with the documented field name."""
    valid = ("demo.csv", b"a,b\n1,2\n")
    assert client.post("/api/datasets", json={}).status_code == 415
    assert client.post("/api/datasets", files={"other": valid}).status_code == 400
    assert client.post("/api/datasets", files=[("file", valid)] * 2).status_code == 400
    assert client.post(
        "/api/datasets", files={"file": valid}, data={"extra": "value"}
    ).status_code == 400
    assert client.post("/api/datasets", files={"file": ("demo.zip", b"a\n1")}).status_code == 415


def test_req001_rejects_malformed_multipart(client: TestClient) -> None:
    """Return a stable public error for a malformed request envelope."""
    response = client.post(
        "/api/datasets",
        content=b"--incorrect\r\n",
        headers={"Content-Type": "multipart/form-data; boundary=expected"},
    )

    assert response.status_code == 400
    assert response.json() == {"detail": "Send exactly one CSV file in the 'file' field."}


def test_req001_bounds_concurrent_uploads_and_keeps_health_available() -> None:
    """Reject simultaneous uploads while letting health and later uploads proceed."""

    async def exercise_requests() -> None:
        """Hold an upload open until the concurrent requests have been checked."""
        began = asyncio.Event()
        finish = asyncio.Event()

        async def chunks() -> AsyncIterator[bytes]:
            """Pause the first request between the opening part and closing boundary."""
            yield b'--demo\r\nContent-Disposition: form-data; name="file"; filename="demo.csv"\r\n\r\n'
            began.set()
            await finish.wait()
            yield b"a,b\n1,2\r\n--demo--\r\n"

        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
            pending = asyncio.create_task(client.post(
                "/api/datasets",
                content=chunks(),
                headers={"Content-Type": "multipart/form-data; boundary=demo"},
            ))
            try:
                await asyncio.wait_for(began.wait(), timeout=2)
                files = {"file": ("demo.csv", b"a,b\n1,2\n")}
                assert (await client.post("/api/datasets", files=files)).status_code == 429
                assert (await client.get("/api/health")).json() == {"status": "ok"}
            finally:
                finish.set()

            assert (await pending).status_code == 201
            assert (await client.post("/api/datasets", files=files)).status_code == 201

    asyncio.run(asyncio.wait_for(exercise_requests(), timeout=5))


def test_req001_documents_the_multipart_contract(client: TestClient) -> None:
    """Expose the upload field and successful schema to API consumers."""
    operation = client.get("/openapi.json").json()["paths"]["/api/datasets"]["post"]
    request_schema = operation["requestBody"]["content"]["multipart/form-data"]["schema"]
    assert request_schema["required"] == ["file"]
    assert request_schema["properties"]["file"]["format"] == "binary"
    response_schema = operation["responses"]["201"]["content"]["application/json"]["schema"]
    assert response_schema["$ref"].endswith("/DatasetResponse")


def test_req017_lists_metadata_limits_and_independent_uploads(client: TestClient) -> None:
    """Give the workspace an authoritative inventory without embedding table previews."""
    initial = client.get("/api/datasets")
    assert initial.status_code == 200
    assert initial.headers["cache-control"].lower() == "no-store"
    assert initial.json() == {
        "datasets": [],
        "storage": {
            "dataset_count": 0,
            "max_datasets": 4,
            "estimated_memory_bytes": 0,
            "max_memory_bytes": 64 * 1024 * 1024,
        },
        "limits": {
            "max_file_bytes": FILE_LIMIT,
            "max_rows": 100_000,
            "max_columns": 100,
            "max_cells": 1_000_000,
        },
    }

    before_upload = datetime.now(UTC)
    csv = b"feature,target\n1,yes\n"
    responses = [
        client.post("/api/datasets", files={"file": ("sample.csv", contents)})
        for contents in (csv, b"number,price\n3,90\n5,99\n")
    ]
    assert [response.status_code for response in responses] == [201, 201]
    first, second = [response.json() for response in responses]

    inventory = client.get("/api/datasets").json()
    assert inventory["storage"]["dataset_count"] == 2
    assert inventory["storage"]["estimated_memory_bytes"] == sum(
        entry["estimated_memory_bytes"] for entry in inventory["datasets"]
    )
    assert {entry["dataset_id"] for entry in inventory["datasets"]} == {
        first["dataset_id"], second["dataset_id"]
    }
    assert first["dataset_id"] != second["dataset_id"]
    assert first["original_size_bytes"] == len(csv)
    assert first["estimated_memory_bytes"] > 0
    timestamp = datetime.fromisoformat(first["uploaded_at"])
    assert timestamp.utcoffset() == before_upload.utcoffset()
    assert before_upload <= timestamp <= datetime.now(UTC)
    assert inventory["datasets"][0] == {
        key: value for key, value in first.items() if key not in {"columns", "preview"}
    }

    detail = client.get(f"/api/datasets/{first['dataset_id']}")
    assert detail.status_code == 200
    assert detail.headers["cache-control"].lower() == "no-store"
    assert detail.json() == first
    assert detail.json()["preview"] == [["1", "yes"]]


def test_req017_rejects_full_inventory_until_explicit_deletion(client: TestClient) -> None:
    """Keep all existing IDs intact and release storage only by explicit deletion."""
    files = {"file": ("sample.csv", b"feature,target\n1,yes\n")}
    uploads = [client.post("/api/datasets", files=files) for _ in range(4)]
    assert all(response.status_code == 201 for response in uploads)
    before_rejection = client.get("/api/datasets").json()

    rejected = client.post("/api/datasets", files=files)
    assert rejected.status_code == 409
    assert "delete" in rejected.json()["detail"].lower()
    assert client.get("/api/datasets").json() == before_rejection

    first = uploads[0].json()
    removed = client.delete(f"/api/datasets/{first['dataset_id']}")
    assert removed.status_code == 204
    assert removed.content == b""
    assert client.get(f"/api/datasets/{first['dataset_id']}").status_code == 404
    after_deletion = client.get("/api/datasets").json()
    assert after_deletion["datasets"] == before_rejection["datasets"][1:]
    assert after_deletion["storage"]["dataset_count"] == 3
    assert after_deletion["storage"]["estimated_memory_bytes"] == (
        before_rejection["storage"]["estimated_memory_bytes"] - first["estimated_memory_bytes"]
    )
    assert client.post("/api/datasets", files=files).status_code == 201


def test_req017_rejects_uploads_exceeding_remaining_or_total_memory(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Reject uploads at both memory limits while leaving earlier datasets intact."""
    files = {"file": ("demo.csv", b"a,b\n1,yes\n")}
    estimate = client.post("/api/datasets", files=files).json().get("estimated_memory_bytes")
    assert isinstance(estimate, int)
    monkeypatch.setattr(dataset_api, "store", DatasetStore(max_bytes=estimate))

    first = client.post("/api/datasets", files=files)
    assert first.status_code == 201
    before_rejection = client.get("/api/datasets").json()
    assert before_rejection["storage"]["max_memory_bytes"] == estimate
    assert before_rejection["storage"]["estimated_memory_bytes"] == estimate
    assert client.post("/api/datasets", files=files).status_code == 409
    oversized = {"file": ("wide.csv", b"a,b\n" + b"1,yes\n" * 50)}
    assert client.post("/api/datasets", files=oversized).status_code == 413
    assert client.get("/api/datasets").json() == before_rejection
    assert client.get(f"/api/datasets/{first.json()['dataset_id']}").json() == first.json()


@pytest.mark.parametrize("method", ["GET", "DELETE"])
def test_req017_distinguishes_invalid_and_missing_dataset_ids(
    client: TestClient, method: str
) -> None:
    """Validate path IDs and report a safe, actionable error for expired references."""
    missing = client.request(method, f"/api/datasets/{uuid4()}")
    assert missing.status_code == 404
    assert "no longer available" in missing.json()["detail"]
    assert client.request(method, "/api/datasets/sample.csv").status_code == 422
