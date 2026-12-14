from io import StringIO

import pytest

from backend.app.core.dataset_store import (
    DatasetStore,
    DatasetStorageFull,
    DatasetStorageLimit,
    StoredDataset,
)
from backend.ml_engine.datasets.dataset import Dataset


def add_sample(store: DatasetStore, dataset: Dataset) -> StoredDataset:
    """Store a sample frame with representative CSV preview metadata.

    Args:
        store: Temporary store for the current test.
        dataset: Parsed two-column fixture.

    Returns:
        The retained dataset entry.
    """
    return store.add(
        dataset,
        original_size_bytes=len(b"feature,target\n1,yes\n"),
        columns=["feature", "target"],
        preview=[["1", "yes"]],
    )


def test_req017_store_rejects_new_entries_at_capacity_and_keeps_stable_ids() -> None:
    """Retain the original engine dataset under the same ID until deletion."""
    store = DatasetStore(max_datasets=1)
    sample = Dataset(StringIO("feature,target\n1,yes\n"), "sample.csv")
    first = add_sample(store, sample)

    with pytest.raises(DatasetStorageFull):
        add_sample(store, sample)

    assert store.get(first.dataset_id) is first
    assert first.dataset is sample
    assert store.delete(first.dataset_id)
    assert not store.delete(first.dataset_id)
    assert store.get(first.dataset_id) is None
    assert store.estimated_memory_bytes == 0
    assert add_sample(store, sample).dataset_id != first.dataset_id


def test_req017_store_rejects_over_budget_frames_without_changing_storage() -> None:
    """Track DataFrame memory and preserve retained frames on either size failure."""
    sample = Dataset(StringIO("feature,target\n1,yes\n"), "sample.csv")
    budget = int(sample.data.memory_usage(deep=True).sum())
    store = DatasetStore(max_bytes=budget)
    first = add_sample(store, sample)
    oversized = Dataset(StringIO("feature,target\n" + "1,yes\n" * 100), "large.csv")

    with pytest.raises(DatasetStorageFull):
        add_sample(store, sample)
    with pytest.raises(DatasetStorageLimit):
        add_sample(store, oversized)

    assert store.list() == (first,)
    assert store.estimated_memory_bytes == budget
