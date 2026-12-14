"""Retain a bounded set of uploaded datasets in the local API process."""

from uuid import UUID, uuid4

from backend.ml_engine.datasets.dataset import Dataset


class DatasetStorageLimit(ValueError):
    """Report that one dataset exceeds the entire store's memory budget."""


class DatasetStore:
    """Keep uploaded datasets in insertion order until capacity requires eviction.

    The API uses the store from its event loop and serializes uploads.

    Attributes:
        _max_bytes: Budget for estimated DataFrame memory.
        _bytes_used: Sum of the estimates for resident datasets.
        _entries: UUIDs mapped to datasets and their insertion-time size.
    """

    def __init__(self, max_bytes: int = 64 * 1024 * 1024) -> None:
        """Create an empty store.

        Args:
            max_bytes: Maximum estimated memory retained across all datasets.
        """
        self._max_bytes = max_bytes
        self._bytes_used = 0
        self._entries: dict[UUID, tuple[Dataset, int]] = {}

    def add(self, dataset: Dataset) -> UUID:
        """Store a dataset, evicting the oldest entries as needed.

        Args:
            dataset: Validated dataset owned by the API.

        Returns:
            The unique identifier assigned to the dataset.

        Raises:
            DatasetStorageLimit: The dataset cannot fit even in an empty store.
        """
        size = int(dataset.data.memory_usage(deep=True).sum())
        if size > self._max_bytes:
            raise DatasetStorageLimit("The parsed CSV exceeds the dataset memory limit.")

        while len(self._entries) >= 4 or self._bytes_used + size > self._max_bytes:
            _, old_size = self._entries.pop(next(iter(self._entries)))
            self._bytes_used -= old_size

        dataset_id = uuid4()
        self._entries[dataset_id] = (dataset, size)
        self._bytes_used += size
        return dataset_id

    def get(self, dataset_id: UUID) -> Dataset | None:
        """Look up a resident dataset without changing the eviction order.

        Args:
            dataset_id: Identifier received when the dataset was uploaded.

        Returns:
            The resident dataset, or None if the identifier is unknown or expired.
        """
        entry = self._entries.get(dataset_id)
        return entry[0] if entry is not None else None
