import asyncio
from collections.abc import AsyncIterator
from uuid import UUID

import httpx
import pytest
from fastapi.testclient import TestClient

from backend.app.main import app

FILE_LIMIT = 10 * 1024 * 1024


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
        (b"a\n" + b"1\n" * 100_001, "100,000 rows"),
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
