"""Define the JSON contract returned after a successful dataset upload."""

from uuid import UUID

from pydantic import BaseModel


class DatasetResponse(BaseModel):
    """Describe an uploaded dataset and its bounded CSV preview.

    Attributes:
        dataset_id: Identifier of the temporary server-side dataset.
        filename: Display basename supplied by the uploader.
        row_count: Number of data rows, excluding the header.
        column_count: Number of columns in the uploaded dataset.
        columns: Header labels in file order.
        preview: Up to ten rows of source text with null for empty fields.
    """

    dataset_id: UUID
    filename: str
    row_count: int
    column_count: int
    columns: list[str]
    preview: list[list[str | None]]
