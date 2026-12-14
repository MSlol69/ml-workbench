"""Validate CSV input before passing it to the independent ML engine."""

import csv
from dataclasses import dataclass
from io import TextIOWrapper
from typing import BinaryIO

from backend.ml_engine.datasets.dataset import Dataset

MAX_FILE_BYTES = 10 * 1024 * 1024
MAX_ROWS = 100_000
MAX_COLUMNS = 100
MAX_CELLS = 1_000_000
MAX_HEADER_CHARS = 128
MAX_PREVIEW_ROWS = 10
MAX_PREVIEW_CHARS = 256


class InvalidCSV(ValueError):
    """Report a CSV problem with a message safe to return to the uploader."""


class UploadLimit(ValueError):
    """Report that an upload exceeds a processing limit."""


@dataclass(frozen=True)
class ParsedUpload:
    """Group the engine dataset with its display-oriented CSV preview.

    Attributes:
        dataset: Parsed data owned by the engine's Dataset class.
        columns: Validated header names in file order.
        preview: Source cells from the first data rows, with empty values as None.
    """

    dataset: Dataset
    columns: list[str]
    preview: list[list[str | None]]


def parse_csv(file: BinaryIO, filename: str) -> ParsedUpload:
    """Validate the CSV structure and construct a dataset from the same stream.

    Args:
        file: Seekable temporary upload already checked against the byte limit.
        filename: Safe display name used by the engine.

    Returns:
        The engine dataset and a preview that preserves the source text.

    Raises:
        InvalidCSV: The contents cannot be decoded or parsed as a supported CSV.
        UploadLimit: The table exceeds a structural resource limit.
    """
    source = TextIOWrapper(file, encoding="utf-8-sig", newline="")
    try:
        # Ignore empty physical lines. Quoted empty values and comma-only rows are data.
        records = (row for row in csv.reader(source, strict=True) if row)
        columns = next(records, [])
        if not columns:
            raise InvalidCSV("The CSV must contain a header and at least one data row.")
        if len(columns) > MAX_COLUMNS:
            raise UploadLimit("The CSV may contain at most 100 columns.")
        if any(
            not column.strip() or not column.isprintable() or len(column) > MAX_HEADER_CHARS
            for column in columns
        ):
            raise InvalidCSV("CSV header labels must be non-blank and at most 128 printable characters.")
        if len(set(columns)) != len(columns):
            raise InvalidCSV("CSV header labels must be unique.")

        preview: list[list[str | None]] = []
        row_count = 0
        for row_count, row in enumerate(records, start=1):
            if row_count > MAX_ROWS:
                raise UploadLimit("The CSV may contain at most 100,000 rows.")
            if row_count * len(columns) > MAX_CELLS:
                raise UploadLimit("The CSV may contain at most 1,000,000 data cells.")
            if len(row) != len(columns):
                raise InvalidCSV(f"Data row {row_count} must have as many fields as the header.")
            if any("\x00" in cell for cell in row):
                raise InvalidCSV("The CSV must not contain NUL characters.")
            if row_count <= MAX_PREVIEW_ROWS:
                preview.append([_preview_cell(cell) for cell in row])

        if not row_count:
            raise InvalidCSV("The CSV must contain at least one data row after the header.")

        # Rewind after the structure pass so Dataset keeps its normal dtype inference.
        source.seek(0)
        try:
            dataset = Dataset(source, filename)
        except UnicodeDecodeError:
            raise
        except ValueError as exc:
            raise InvalidCSV("The CSV table could not be read. Check the header and data rows.") from exc

        if dataset.data.shape != (row_count, len(columns)) or dataset.columns != columns:
            raise InvalidCSV("The CSV could not be read as a consistent table. Check for blank records.")
        return ParsedUpload(dataset, columns, preview)
    except UnicodeDecodeError as exc:
        raise InvalidCSV("Save the CSV with UTF-8 encoding and upload it again.") from exc
    except csv.Error as exc:
        raise InvalidCSV("The CSV is malformed or contains an oversized field. Check quoting and field lengths.") from exc
    finally:
        # The multipart form owns the underlying temporary file.
        source.detach()


def _preview_cell(cell: str) -> str | None:
    """Return bounded source text, using None for an empty field.

    Args:
        cell: Decoded field from a validated CSV row.

    Returns:
        Cell text with an ellipsis if truncated, or None for an empty field.
    """
    if len(cell) > MAX_PREVIEW_CHARS:
        return cell[:MAX_PREVIEW_CHARS - 1] + "…"
    return cell or None
