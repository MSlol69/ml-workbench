from io import StringIO

import pytest

from backend.app.core.dataset_store import DatasetStore, DatasetStorageLimit
from backend.ml_engine.datasets.dataset import Dataset


def test_req001_dataset_store_evicts_oldest_by_count() -> None:
    """Keep the freshest four uploads available by their original IDs."""
    store = DatasetStore()
    datasets = [Dataset(StringIO(f"feature,target\n{i},yes\n"), f"{i}.csv") for i in range(5)]
    ids = [store.add(dataset) for dataset in datasets]

    assert store.get(ids[0]) is None
    for dataset_id, dataset in zip(ids[1:], datasets[1:], strict=True):
        assert store.get(dataset_id) is dataset


def test_req001_dataset_store_evicts_by_bytes_and_preserves_data_on_rejection() -> None:
    """Count DataFrame memory and reject an oversized frame before evicting others."""
    sample = Dataset(StringIO("feature,target\n1,yes\n"), "sample.csv")
    store = DatasetStore(max_bytes=int(sample.data.memory_usage(deep=True).sum()))
    first = store.add(sample)
    second = store.add(sample)
    oversized = Dataset(StringIO("feature,target\n" + "1,yes\n" * 100), "large.csv")

    with pytest.raises(DatasetStorageLimit):
        store.add(oversized)

    assert store.get(first) is None
    assert store.get(second) is sample
