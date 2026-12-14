"""Receive exactly one bounded multipart CSV upload."""

from asyncio import Lock
from ntpath import basename

from fastapi import APIRouter, HTTPException, Request
from starlette.concurrency import run_in_threadpool
from starlette.datastructures import UploadFile
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.types import Message

from ..core.dataset_store import DatasetStorageLimit, DatasetStore
from ..schemas.dataset import DatasetResponse
from ..services.dataset_upload import InvalidCSV, MAX_FILE_BYTES, UploadLimit, parse_csv

router = APIRouter()
store = DatasetStore()
upload_lock = Lock()

MAX_REQUEST_BYTES = MAX_FILE_BYTES + 64 * 1024
FILE_LIMIT_DETAIL = "The CSV file may be at most 10 MiB."
FORM_DETAIL = "Send exactly one CSV file in the 'file' field."


@router.post(
    "/datasets",
    status_code=201,
    response_model=DatasetResponse,
    openapi_extra={
        "requestBody": {
            "required": True,
            "content": {
                "multipart/form-data": {
                    "schema": {
                        "type": "object",
                        "required": ["file"],
                        "properties": {"file": {"type": "string", "format": "binary"}},
                    }
                }
            },
        }
    },
    responses={
        400: {"description": "Malformed multipart upload or incorrect file field"},
        413: {"description": "Upload or parsed dataset exceeds a resource limit"},
        415: {"description": "Unsupported upload format"},
        422: {"description": "The CSV contents are invalid"},
        429: {"description": "Another upload is in progress"},
    },
)
async def upload_dataset(request: Request) -> DatasetResponse:
    """Validate, parse and retain one CSV, returning its identifier and preview.

    Args:
        request: Multipart request containing a single file part.

    Returns:
        Metadata describing the retained dataset.

    Raises:
        HTTPException: The upload format, contents, size or concurrency is invalid.
    """
    content_type = request.headers.get("content-type", "").partition(";")[0].strip().lower()
    if content_type != "multipart/form-data":
        raise HTTPException(415, "Upload a .csv file using multipart/form-data.")
    if upload_lock.locked():
        raise HTTPException(429, "Another dataset upload is in progress. Try again shortly.")

    bytes_received = 0

    async def receive_with_limit() -> Message:
        """Count actual ASGI body bytes before the multipart parser receives them.

        Returns:
            The next ASGI request message.

        Raises:
            UploadLimit: The multipart request exceeds the total byte budget.
        """
        nonlocal bytes_received
        message = await request.receive()
        if message["type"] == "http.request":
            bytes_received += len(message.get("body", b""))
            if bytes_received > MAX_REQUEST_BYTES:
                raise UploadLimit(FILE_LIMIT_DETAIL)
        return message

    # Keep Starlette's form cleanup and cap the stream before it can spool file data.
    bounded_request = Request(request.scope, receive_with_limit)
    async with upload_lock:
        try:
            async with bounded_request.form(max_files=1, max_fields=0) as form:
                upload = form.get("file")
                if not isinstance(upload, UploadFile) or upload.size is None:
                    raise HTTPException(400, FORM_DETAIL)
                filename = basename(upload.filename or "")
                if not filename.lower().endswith(".csv") or len(filename) <= 4:
                    raise HTTPException(415, "Choose a file with a .csv extension.")
                if len(filename) > 255 or not filename.isprintable():
                    raise HTTPException(422, "Use a filename with at most 255 printable characters.")
                if upload.size > MAX_FILE_BYTES:
                    raise UploadLimit(FILE_LIMIT_DETAIL)
                parsed = await run_in_threadpool(parse_csv, upload.file, filename)
        except StarletteHTTPException as exc:
            if exc.status_code == 400:
                raise HTTPException(400, FORM_DETAIL) from exc
            raise
        except UploadLimit as exc:
            raise HTTPException(413, str(exc)) from exc
        except InvalidCSV as exc:
            raise HTTPException(422, str(exc)) from exc

        try:
            dataset_id = store.add(parsed.dataset)
        except DatasetStorageLimit as exc:
            raise HTTPException(413, str(exc)) from exc
        rows, columns = parsed.dataset.data.shape
        return DatasetResponse(
            dataset_id=dataset_id,
            filename=filename,
            row_count=rows,
            column_count=columns,
            columns=parsed.columns,
            preview=parsed.preview,
        )
