"""Define the public dataset inventory and detail contracts."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from ..services.dataset_upload import MAX_HEADER_CHARS


class DatasetMetadata(BaseModel):
    """Describe one upload without its potentially wide preview.

    Attributes:
        dataset_id: Identifier of the temporary server-side dataset.
        filename: Display basename supplied by the uploader.
        row_count: Number of data rows, excluding the header.
        column_count: Number of columns in the uploaded dataset.
        original_size_bytes: Number of bytes in the received CSV.
        uploaded_at: UTC timestamp when the backend accepted the upload.
        estimated_memory_bytes: Estimated retained DataFrame size.
        default_target: Exact name of the current optional default target.
    """

    dataset_id: UUID
    filename: str
    row_count: int
    column_count: int
    original_size_bytes: int
    uploaded_at: datetime
    estimated_memory_bytes: int
    default_target: str | None


class DatasetTargetUpdate(BaseModel):
    """Set a default to an exact source label or deliberately clear it with null.

    Attributes:
        target: Optional target value. The field itself is required.
    """

    model_config = ConfigDict(extra="forbid", strict=True)
    target: str | None = Field(max_length=MAX_HEADER_CHARS)


class DatasetResponse(DatasetMetadata):
    """Include the original column labels and a bounded preview for one upload.

    Attributes:
        columns: Header labels in file order.
        preview: Up to ten rows of source text with null for empty fields.
    """

    columns: list[str]
    preview: list[list[str | None]]


class DatasetStorageUsage(BaseModel):
    """Report current server-side storage consumption and capacity.

    Attributes:
        dataset_count: Number of resident datasets.
        max_datasets: Maximum number of resident datasets.
        estimated_memory_bytes: Estimated retained memory across all datasets.
        max_memory_bytes: Maximum estimated retained memory across all datasets.
    """

    dataset_count: int
    max_datasets: int
    estimated_memory_bytes: int
    max_memory_bytes: int


class DatasetUploadLimits(BaseModel):
    """Report the server's structural limits for CSV uploads.

    Attributes:
        max_file_bytes: Maximum size of the original CSV.
        max_rows: Maximum number of data rows, excluding the header.
        max_columns: Maximum number of columns.
        max_cells: Maximum number of data cells, excluding the header.
    """

    max_file_bytes: int
    max_rows: int
    max_columns: int
    max_cells: int


class DatasetInventory(BaseModel):
    """Return one consistent snapshot for the Uploaded Data page.

    Attributes:
        datasets: Metadata for all resident datasets in upload order.
        storage: Current storage usage and capacity.
        limits: Resource limits that apply to a new upload.
    """

    datasets: list[DatasetMetadata]
    storage: DatasetStorageUsage
    limits: DatasetUploadLimits
