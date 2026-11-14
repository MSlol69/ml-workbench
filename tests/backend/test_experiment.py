import io

from sklearn.linear_model import LinearRegression

from backend.ml_engine.datasets.dataset import Dataset
from backend.ml_engine.experiments.experiment import Experiment
from backend.ml_engine.models.model_config import ModelConfig
import pytest
# Dataset class

@pytest.fixture
def dataset():
    csv_file = io.StringIO(
        "age,income\n"
        "25,50000\n"
        "30,65000\n"
        "32,70000\n"
        "34,75000\n"
        "26,750000\n"
        "25,25000\n"
        "32,10000\n"
        "34,9000\n"
        "29,90000\n"
        "39,99000\n"

    )
    ds = Dataset(csv_file, name="test_dataset")
    ds.set_y_label("income")
    return ds

@pytest.fixture
def experiment(dataset):
    name="test_experiment"
    test_size = 0.3
    random_state = 42
    return Experiment(dataset, name, test_size, random_state)

def test_init_experiment(experiment, dataset):
    assert experiment.name == "test_experiment"
    assert experiment.test_size == 0.3
    assert experiment.random_state == 42
    assert experiment.dataset == dataset

def test_split_data_with_dataset(experiment):
    assert len(experiment.split_data()) == 4
    #reproducibility
    X_train_1, X_test_1, y_train_1, y_test_1 = experiment.split_data()
    X_train_2, X_test_2, y_train_2, y_test_2 = experiment.split_data()
    assert X_train_1.equals(X_train_2)
    assert y_train_1.equals(y_train_2)
    assert X_test_1.equals(X_test_2)
    assert y_test_1.equals(y_test_2)
    #correct length
    assert len(X_train_1) == 7 == len(y_train_1)
    assert len(X_test_1) == 3 == len(y_test_1)
    #matching indices
    assert X_train_1.index.equals(y_train_1.index)
    assert X_test_1.index.equals(y_test_1.index)
    #no overlap
    assert set(X_train_1.index).isdisjoint(X_test_1.index)
    assert set(y_train_1.index).isdisjoint(y_test_1.index)


def test_split_data_without_dataset(experiment):
    experiment.dataset = None
    with pytest.raises(ValueError):
        experiment.split_data()

def test_models(experiment):
    assert experiment.models == []
    config = ModelConfig(LinearRegression())
    experiment.models = [config]
    assert experiment.models == [config]
    experiment.models = []
    assert experiment.models == []

def test_models_invalid(experiment):
    config = ModelConfig(LinearRegression())
    experiment.models = [config]
    with pytest.raises(ValueError):
        experiment.models = ["config"]
    with pytest.raises(ValueError):
        experiment.models = [LinearRegression()]
    with pytest.raises(ValueError):
        experiment.models = [1]
    assert experiment.models == [config]

def test_models_copies(experiment):
    config = ModelConfig(LinearRegression())
    models = [config]
    experiment.models = models
    assert experiment.models == models
    models.clear()
    assert experiment.models == [config]

def test_models_two_experiments():
    exp1 = Experiment(Dataset, name="test_experiment1", test_size=0.5)
    exp2 = Experiment(Dataset, name="test_experiment2", test_size=0.5)
    assert exp1.models == exp2.models == []
    config = ModelConfig(LinearRegression())
    exp1.models = [config]
    assert exp1.models != exp2.models

def test_add_model(experiment):
    config = ModelConfig(LinearRegression())
    experiment.add_model(config)
    assert experiment.models == [config]

    with pytest.raises(ValueError):
        experiment.add_model(LinearRegression())
    with pytest.raises(ValueError):
        experiment.add_model("config")
    with pytest.raises(ValueError):
        experiment.add_model(1)

    assert experiment.models == [config]


def test_remove_model(experiment):
    config = ModelConfig(LinearRegression())
    config2 = ModelConfig(LinearRegression(), name="config2")
    experiment.add_model(config)

    assert not experiment.remove_model(config2)
    assert experiment.remove_model(config)
    assert experiment.models == []

    with pytest.raises(ValueError):
        experiment.remove_model(LinearRegression())
    with pytest.raises(ValueError):
        experiment.remove_model("config")
    with pytest.raises(ValueError):
        experiment.remove_model(1)

    assert experiment.models == []