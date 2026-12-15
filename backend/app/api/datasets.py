"""Expose the bounded CSV inventory, upload and removal operations."""

from asyncio import Lock
from ntpath import basename
from uuid import UUID
from typing import Annotated

from fastapi import Query

from fastapi import APIRouter, HTTPException, Request, Response
from starlette.concurrency import run_in_threadpool
from starlette.datastructures import UploadFile
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.types import Message

from ..core.execution_store import ExecutionRejection, execution_store
from ..core.limits import MAX_CELLS, MAX_COLUMNS, MAX_EXECUTIONS, MAX_FILE_BYTES, MAX_ROWS
from ..core.dataset_store import DatasetStorageFull, DatasetStorageLimit, DatasetStore
from ..schemas.dataset import (
    DatasetInventory,
    DatasetMetadata,
    DatasetResponse,
    DatasetStorageUsage,
    DatasetTargetUpdate,
    DatasetUploadLimits,
)
from ..services.dataset_upload import (
    InvalidCSV,
    UploadLimit,
    parse_csv,
)

router = APIRouter()
store = DatasetStore()
upload_lock = Lock()

MAX_REQUEST_BYTES = MAX_FILE_BYTES + 64 * 1024
FILE_LIMIT_DETAIL = f"The CSV file may be at most {MAX_FILE_BYTES / 1024**2:g} MiB."
FORM_DETAIL = "Send exactly one CSV file in the 'file' field."
MISSING_DATASET_DETAIL = "This dataset is no longer available. Upload the CSV again or select another dataset."


@router.get("/datasets")
async def list_datasets(response: Response) -> DatasetInventory:
    """List current uploads and report storage and upload limits.

    Args:
        response: Outgoing response used to disable browser caching.

    Returns:
        A snapshot of the current inventory, resource use and capacities.
    """
    response.headers["Cache-Control"] = "no-store"
    entries = store.list()
    return DatasetInventory(
        datasets=[DatasetMetadata.model_validate(entry, from_attributes=True) for entry in entries],
        storage=DatasetStorageUsage(
            dataset_count=len(entries),
            max_datasets=store.max_datasets,
            estimated_memory_bytes=store.estimated_memory_bytes,
            max_memory_bytes=store.max_bytes,
        ),
        limits=DatasetUploadLimits(
            max_file_bytes=MAX_FILE_BYTES,
            max_rows=MAX_ROWS,
            max_columns=MAX_COLUMNS,
            max_cells=MAX_CELLS,
        ),
    )


@router.get("/datasets/{dataset_id}", responses={404: {"description": "Dataset unavailable"}})
async def get_dataset(dataset_id: UUID, response: Response) -> DatasetResponse:
    """Retrieve a resident dataset's metadata and source preview.

    Args:
        dataset_id: UUID returned when the dataset was uploaded.
        response: Outgoing response used to disable browser caching.

    Returns:
        The requested dataset's metadata and preview.

    Raises:
        HTTPException: The dataset has expired or does not exist.
    """
    entry = store.get(dataset_id)
    if entry is None:
        raise HTTPException(404, MISSING_DATASET_DETAIL, headers={"Cache-Control": "no-store"})
    response.headers["Cache-Control"] = "no-store"
    return DatasetResponse.model_validate(entry, from_attributes=True)


@router.patch("/datasets/{dataset_id}/target", responses={404: {"description": "Dataset unavailable"}})
async def update_dataset_target(
    dataset_id: UUID, update: DatasetTargetUpdate, response: Response,
) -> DatasetMetadata:
    """Set or clear a resident dataset's optional default target.

    Args:
        dataset_id: UUID returned when the dataset was uploaded.
        update: Exact target label or explicit null to clear the default.
        response: Outgoing response used to disable browser caching.

    Returns:
        Updated dataset metadata without its preview.

    Raises:
        HTTPException: The dataset or column is unavailable.
    """
    try:
        entry = store.set_default_target(dataset_id, update.target)
    except ValueError:
        raise HTTPException(422, "Select an existing dataset column as the default target.") from None
    if entry is None:
        raise HTTPException(404, MISSING_DATASET_DETAIL)
    response.headers["Cache-Control"] = "no-store"
    return DatasetMetadata.model_validate(entry, from_attributes=True)


@router.delete(
    "/datasets/{dataset_id}",
    status_code=204,
    responses={404: {"description": "Dataset unavailable"}},
)
async def delete_dataset(
    dataset_id: UUID, confirm_execution: Annotated[list[UUID] | None, Query(max_length=MAX_EXECUTIONS)] = None,
) -> None:
    """Remove a resident dataset and release its estimated storage allocation.

    Args:
        dataset_id: UUID returned when the dataset was uploaded.

    Raises:
        HTTPException: The dataset has expired or does not exist.
    """
    try:
        execution_store.delete_dataset(dataset_id, set(confirm_execution or ()), store.delete)
    except ExecutionRejection as error:
        raise HTTPException(error.status, str(error)) from None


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
        409: {"description": "The dataset store has reached its count or remaining memory limit"},
        413: {"description": "Upload or parsed dataset exceeds a resource limit"},
        415: {"description": "Unsupported upload format"},
        422: {"description": "The CSV contents are invalid"},
        429: {"description": "Another upload is in progress"},
    },
)
async def upload_dataset(request: Request, response: Response) -> DatasetResponse:
    """Validate, parse and retain one CSV, returning its identifier and preview.

    Args:
        request: Multipart request containing a single file part.
        response: Outgoing response used to disable browser caching.

    Returns:
        Metadata describing the retained dataset.

    Raises:
        HTTPException: The upload fails validation or the dataset cannot be stored.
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
                original_size_bytes = upload.size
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
            entry = store.add(
                parsed.dataset,
                original_size_bytes=original_size_bytes,
                columns=parsed.columns,
                preview=parsed.preview,
            )
        except DatasetStorageFull as exc:
            raise HTTPException(409, str(exc)) from exc
        except DatasetStorageLimit as exc:
            raise HTTPException(413, str(exc)) from exc
        response.headers["Cache-Control"] = "no-store"
        return DatasetResponse.model_validate(entry, from_attributes=True)
