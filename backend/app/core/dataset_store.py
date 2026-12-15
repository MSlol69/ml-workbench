"""Retain a bounded set of uploaded datasets in the local API process."""

from dataclasses import dataclass
from datetime import UTC, datetime
from uuid import UUID, uuid4

from backend.ml_engine.datasets.dataset import Dataset
from .limits import MAX_DATASET_BYTES, MAX_DATASETS


class DatasetStorageLimit(ValueError):
    """Report that one dataset exceeds the entire store's memory budget."""


class DatasetStorageFull(ValueError):
    """Report that a valid dataset cannot fit alongside the existing uploads."""


@dataclass(frozen=True)
class StoredDataset:
    """Hold shared input data and immutable preview metadata for one upload.

    Feature values and the preview are shared read-only. Dataset management
    may change the default target, while each experiment owns its own target.

    Attributes:
        dataset_id: UUID assigned to this upload.
        dataset: Parsed input data.
        original_size_bytes: Size of the received CSV before parsing.
        estimated_memory_bytes: Retained DataFrame size estimated at insertion.
        uploaded_at: UTC time when the upload was accepted.
        columns: Source header labels in file order.
        preview: Bounded source rows with empty values represented as None.
    """

    dataset_id: UUID
    dataset: Dataset
    original_size_bytes: int
    estimated_memory_bytes: int
    uploaded_at: datetime
    columns: tuple[str, ...]
    preview: tuple[tuple[str | None, ...], ...]

    @property
    def filename(self) -> str:
        """Return the sanitized display name recorded at upload."""
        return self.dataset.name

    @property
    def row_count(self) -> int:
        """Return the number of parsed data rows."""
        return self.dataset.data.shape[0]

    @property
    def column_count(self) -> int:
        """Return the number of source columns."""
        return len(self.columns)

    @property
    def default_target(self) -> str | None:
        """Read the current dataset default for inventory and detail responses."""
        return self.dataset.y_label


class DatasetStore:
    """Keep uploaded datasets until explicit deletion or process shutdown.

    The API serializes uploads and mutates the store synchronously from its
    event loop so capacity checks and accounting form a single operation.

    Attributes:
        max_bytes: Budget for estimated DataFrame memory.
        max_datasets: Maximum number of retained datasets.
        _bytes_used: Sum of the estimates for resident datasets.
        _entries: Datasets in insertion order, indexed by UUID.
    """

    def __init__(self, max_bytes: int = MAX_DATASET_BYTES, max_datasets: int = MAX_DATASETS) -> None:
        """Create an empty store.

        Args:
            max_bytes: Maximum estimated memory retained across all datasets.
            max_datasets: Maximum number of retained datasets.
        """
        self.max_bytes = max_bytes
        self.max_datasets = max_datasets
        self._bytes_used = 0
        self._entries: dict[UUID, StoredDataset] = {}

    def add(
        self,
        dataset: Dataset,
        *,
        original_size_bytes: int,
        columns: list[str],
        preview: list[list[str | None]],
    ) -> StoredDataset:
        """Store a dataset only when the count and memory budgets permit it.

        Args:
            dataset: Validated dataset owned by the API.
            original_size_bytes: Number of bytes in the original CSV.
            columns: Validated source column labels.
            preview: Validated and bounded source preview.

        Returns:
            The retained upload with its assigned identifier and metadata.

        Raises:
            DatasetStorageLimit: The dataset cannot fit even in an empty store.
            DatasetStorageFull: An existing dataset must be removed first.
        """
        size = int(dataset.data.memory_usage(deep=True).sum())
        if size > self.max_bytes:
            raise DatasetStorageLimit("The parsed CSV exceeds the dataset memory limit.")
        if len(self._entries) >= self.max_datasets or self._bytes_used + size > self.max_bytes:
            raise DatasetStorageFull("Dataset storage is full. Delete an uploaded dataset and try again.")

        entry = StoredDataset(
            dataset_id=uuid4(),
            dataset=dataset,
            original_size_bytes=original_size_bytes,
            estimated_memory_bytes=size,
            uploaded_at=datetime.now(UTC),
            columns=tuple(columns),
            preview=tuple(tuple(row) for row in preview),
        )
        self._entries[entry.dataset_id] = entry
        self._bytes_used += size
        return entry

    def get(self, dataset_id: UUID) -> StoredDataset | None:
        """Look up a resident dataset by its upload identifier.

        Args:
            dataset_id: Identifier received when the dataset was uploaded.

        Returns:
            The resident dataset, or None if the identifier is unknown or expired.
        """
        return self._entries.get(dataset_id)

    def list(self) -> tuple[StoredDataset, ...]:
        """Return a snapshot of the resident uploads in insertion order."""
        return tuple(self._entries.values())

    def set_default_target(self, dataset_id: UUID, target: str | None) -> StoredDataset | None:
        """Update only the default of an available upload without changing accounting.

        Args:
            dataset_id: Identifier received when the dataset was uploaded.
            target: Exact source column label, or None to clear the default.

        Returns:
            The updated entry, or None if the dataset is unavailable.

        Raises:
            ValueError: The target is absent, leaving the previous default intact.
        """
        entry = self._entries.get(dataset_id)
        if entry is not None:
            entry.dataset.set_y_label(target)
        return entry

    @property
    def estimated_memory_bytes(self) -> int:
        """Return the sum of the retained DataFrame memory estimates."""
        return self._bytes_used

    def delete(self, dataset_id: UUID) -> bool:
        """Remove the requested upload and release its storage allocation.

        Args:
            dataset_id: Identifier to remove.

        Returns:
            True when an entry was removed and False when it was unavailable.
        """
        entry = self._entries.pop(dataset_id, None)
        if entry is None:
            return False
        self._bytes_used -= entry.estimated_memory_bytes
        return True
