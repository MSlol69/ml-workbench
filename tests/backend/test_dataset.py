import io
from backend.ml_engine.datasets.dataset import Dataset
import pytest
# Dataset class

@pytest.fixture
def dataset():
    csv_file = io.StringIO(
        "age,income\n"
        "25,50000\n"
        "30,65000\n"
    )

    return Dataset(csv_file, name="test_dataset")

def test_dataset_loads_csv(dataset):
    assert dataset.data.shape == (2, 2)
    assert dataset.columns == ["age", "income"]

def test_set_valid_y_label(dataset):
    dataset.set_y_label("age")
    assert dataset.y_label == "age"

def test_set_invalid_y_label(dataset):
    with pytest.raises(ValueError):
        dataset.set_y_label("nonexistent")

def test_get_features_target(dataset):
    dataset.set_y_label("age")
    X, y = dataset.get_features_target()
    assert "age" not in X.columns
    assert y.name == "age"
    assert "age" in dataset.data.columns #preserving of original df

def test_get_features_target_without_label(dataset):
    with pytest.raises(ValueError):
        dataset.get_features_target()
