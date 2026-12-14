import io
from backend.ml_engine.datasets.dataset import Dataset
import pytest

@pytest.fixture
def dataset() -> Dataset:
    """Create a dataset from an in-memory CSV fixture.

    Returns:
        A dataset without a selected target.
    """
    csv_file = io.StringIO(
        "age,income\n"
        "25,50000\n"
        "30,65000\n"
    )

    return Dataset(csv_file, name="test_dataset")

def test_dataset_loads_csv(dataset: Dataset) -> None:
    """Verify that the CSV loads with the expected columns and data.

    Args:
        dataset: In-memory dataset fixture for this test module.
    """
    assert dataset.data.shape == (2, 2)
    assert dataset.columns == ["age", "income"]

def test_set_valid_y_label(dataset: Dataset) -> None:
    """Verify that selecting an existing column stores its name.

    Args:
        dataset: In-memory dataset fixture for this test module.
    """
    dataset.set_y_label("age")
    assert dataset.y_label == "age"

def test_set_invalid_y_label(dataset: Dataset) -> None:
    """Verify that selecting an unknown column raises a validation error.

    Args:
        dataset: In-memory dataset fixture for this test module.
    """
    with pytest.raises(ValueError):
        dataset.set_y_label("nonexistent")

def test_get_features_target(dataset: Dataset) -> None:
    """Verify that features exclude the target and that the target values are preserved.

    Args:
        dataset: In-memory dataset fixture for this test module.
    """
    dataset.set_y_label("age")
    X, y = dataset.get_features_target()
    assert "age" not in X.columns
    assert y.name == "age"
    # Extracting features must leave the target available in the source data.
    assert "age" in dataset.data.columns

def test_get_features_target_without_label(dataset: Dataset) -> None:
    """Verify that feature extraction requires a selected target.

    Args:
        dataset: In-memory dataset fixture for this test module.
    """
    with pytest.raises(ValueError):
        dataset.get_features_target()
