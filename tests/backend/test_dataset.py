import io
from backend.ml_engine.datasets.dataset import Dataset
import pytest
# Dataset class

def test_dataset_loads_csv():
    csv_file = io.StringIO(
        "age,income\n"
        "25,50000\n"
        "30,65000\n"
        )
    dataset = Dataset(csv_file, name="test_dataset")

    assert dataset.data.shape == (2,2)
    assert dataset.columns == ["age", "income"]

    dataset.set_y_label("age")
    assert dataset.y_label == "age"

    dataset.set_y_label("income")
    assert dataset.y_label == "income"

    with pytest.raises(ValueError):
        dataset.set_y_label("nonexistent")