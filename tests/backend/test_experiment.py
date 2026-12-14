import io

import pandas as pd
from sklearn.linear_model import LinearRegression

from backend.ml_engine.datasets.dataset import Dataset
from backend.ml_engine.experiments.experiment import Experiment
from backend.ml_engine.models.model_config import ModelConfig
from backend.ml_engine.preprocessing.preprocessing_config import PreprocessingConfig
import pytest

@pytest.fixture
def dataset() -> Dataset:
    """Build an in-memory dataset with a configured target for split tests.

    Returns:
        A dataset with its target selected.
    """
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
def experiment(dataset: Dataset) -> Experiment:
    """Create an experiment with a fixed split seed and test fraction.

    Args:
        dataset: In-memory dataset fixture for this test module.

    Returns:
        The experiment using the dataset fixture.
    """
    name="test_experiment"
    test_size = 0.3
    random_state = 42
    return Experiment(dataset, name, test_size, random_state)

@pytest.fixture
def preprocessing_config() -> PreprocessingConfig:
    """Provide the primary preprocessing options for collection tests.

    Returns:
        A valid preprocessing configuration.
    """
    return PreprocessingConfig(
        name="standard",
        numerical_scaler="StandardScaler",
        missing_numerical_values="mean",
        missing_categorical_values="most_frequent",
        categorical_encoding="OneHotEncoder"
    )


@pytest.fixture
def second_preprocessing_config() -> PreprocessingConfig:
    """Provide a second valid configuration for tests that distinguish entries.

    Returns:
        A preprocessing configuration distinct from the first fixture.
    """
    return PreprocessingConfig(
        name="minmax",
        numerical_scaler="MinMaxScaler",
        missing_numerical_values="median",
        missing_categorical_values="constant",
        categorical_encoding="OrdinalEncoder"
    )

def test_init_experiment(experiment: Experiment, dataset: Dataset) -> None:
    """Verify that initialization retains the experiment's dataset and split settings.

    Args:
        experiment: Configured experiment fixture for the scenario.
        dataset: In-memory dataset fixture for this test module.
    """
    assert experiment.name == "test_experiment"
    assert experiment.test_size == 0.3
    assert experiment.random_state == 42
    assert experiment.dataset == dataset

def test_split_data_with_dataset(experiment: Experiment) -> None:
    """Verify that the split is repeatable and keeps feature and target rows aligned.

    Args:
        experiment: Configured experiment fixture for the scenario.
    """
    assert len(experiment.split_data()) == 4
    X_train_1, X_test_1, y_train_1, y_test_1 = experiment.split_data()
    X_train_2, X_test_2, y_train_2, y_test_2 = experiment.split_data()
    assert isinstance(X_train_1, pd.DataFrame) and isinstance(X_train_2, pd.DataFrame)
    assert isinstance(X_test_1, pd.DataFrame) and isinstance(X_test_2, pd.DataFrame)
    assert isinstance(y_train_1, pd.Series) and isinstance(y_train_2, pd.Series)
    assert isinstance(y_test_1, pd.Series) and isinstance(y_test_2, pd.Series)
    assert X_train_1.equals(X_train_2)
    assert y_train_1.equals(y_train_2)
    assert X_test_1.equals(X_test_2)
    assert y_test_1.equals(y_test_2)
    assert len(X_train_1) == 7 == len(y_train_1)
    assert len(X_test_1) == 3 == len(y_test_1)
    assert X_train_1.index.equals(y_train_1.index)
    assert X_test_1.index.equals(y_test_1.index)
    # Disjoint partitions prevent the same sample from being used for training and evaluation.
    assert set(X_train_1.index).isdisjoint(X_test_1.index)
    assert set(y_train_1.index).isdisjoint(y_test_1.index)


def test_split_data_without_dataset(experiment: Experiment) -> None:
    """Verify that splitting requires a dataset.

    Args:
        experiment: Configured experiment fixture for the scenario.
    """
    experiment.dataset = None  # type: ignore[assignment]
    with pytest.raises(ValueError):
        experiment.split_data()

def test_models(experiment: Experiment) -> None:
    """Verify that assigning model configurations makes them available to the experiment.

    Args:
        experiment: Configured experiment fixture for the scenario.
    """
    assert experiment.models == []
    config = ModelConfig(LinearRegression())
    experiment.models = [config]
    assert experiment.models == [config]
    experiment.models = []
    assert experiment.models == []

def test_models_invalid(experiment: Experiment) -> None:
    """Verify that the model setter rejects invalid inputs.

    Args:
        experiment: Configured experiment fixture for the scenario.
    """
    config = ModelConfig(LinearRegression())
    experiment.models = [config]
    with pytest.raises(ValueError):
        experiment.models = ["config"]  # type: ignore[list-item]
    with pytest.raises(ValueError):
        experiment.models = [LinearRegression()]  # type: ignore[list-item]
    with pytest.raises(ValueError):
        experiment.models = [1]  # type: ignore[list-item]
    assert experiment.models == [config]

def test_models_copies(experiment: Experiment) -> None:
    """Verify that model collection access does not expose the internal list.

    Args:
        experiment: Configured experiment fixture for the scenario.
    """
    config = ModelConfig(LinearRegression())
    models = [config]
    experiment.models = models
    assert experiment.models == models
    models.clear()
    assert experiment.models == [config]

def test_models_two_experiments(dataset: Dataset) -> None:
    """Verify that separate experiments do not share their model collections.

    Args:
        dataset: Dataset shared by both experiments.
    """
    exp1 = Experiment(dataset, name="test_experiment1", test_size=0.5)
    exp2 = Experiment(dataset, name="test_experiment2", test_size=0.5)
    assert exp1.models == exp2.models == []
    config = ModelConfig(LinearRegression())
    exp1.models = [config]
    assert exp1.models != exp2.models

def test_add_model(experiment: Experiment) -> None:
    """Verify that adding a model accepts only a valid model configuration.

    Args:
        experiment: Configured experiment fixture for the scenario.
    """
    config = ModelConfig(LinearRegression())
    experiment.add_model(config)
    assert experiment.models == [config]

    with pytest.raises(ValueError):
        experiment.add_model(LinearRegression())  # type: ignore[arg-type]
    with pytest.raises(ValueError):
        experiment.add_model("config")  # type: ignore[arg-type]
    with pytest.raises(ValueError):
        experiment.add_model(1)  # type: ignore[arg-type]

    assert experiment.models == [config]


def test_remove_model(experiment: Experiment) -> None:
    """Verify that removing a model reports success and handles a missing entry.

    Args:
        experiment: Configured experiment fixture for the scenario.
    """
    config = ModelConfig(LinearRegression())
    config2 = ModelConfig(LinearRegression(), name="config2")
    experiment.add_model(config)

    assert not experiment.remove_model(config2)
    assert experiment.remove_model(config)
    assert experiment.models == []

    with pytest.raises(ValueError):
        experiment.remove_model(LinearRegression())  # type: ignore[arg-type]
    with pytest.raises(ValueError):
        experiment.remove_model("config")  # type: ignore[arg-type]
    with pytest.raises(ValueError):
        experiment.remove_model(1)  # type: ignore[arg-type]

    assert experiment.models == []

def test_preprocessing_configs_default_empty(dataset: Dataset) -> None:
    """Verify that the preprocessing list defaults to empty.

    Args:
        dataset: In-memory dataset fixture for this test module.
    """
    experiment = Experiment(dataset=dataset)

    assert experiment.preprocessing_configs == []


def test_preprocessing_configs_initialization(
    dataset: Dataset, preprocessing_config: PreprocessingConfig
) -> None:
    """Verify that construction accepts an initial preprocessing collection.

    Args:
        dataset: In-memory dataset fixture for this test module.
        preprocessing_config: Primary preprocessing configuration fixture.
    """
    experiment = Experiment(
        dataset=dataset,
        preprocessing_configs=[preprocessing_config]
    )

    assert experiment.preprocessing_configs == [preprocessing_config]


def test_preprocessing_configs_assignment(
    dataset: Dataset, preprocessing_config: PreprocessingConfig
) -> None:
    """Verify that assignment can replace the preprocessing collection.

    Args:
        dataset: In-memory dataset fixture for this test module.
        preprocessing_config: Primary preprocessing configuration fixture.
    """
    experiment = Experiment(dataset=dataset)

    experiment.preprocessing_configs = [preprocessing_config]

    assert experiment.preprocessing_configs == [preprocessing_config]


@pytest.mark.parametrize(
    "invalid_configs",
    [
        "invalid",
        42,
        {"name": "config"},
        (1, 2),
        [42],
        ["invalid"],
    ]
)
def test_invalid_preprocessing_configs_assignment(
    dataset: Dataset, invalid_configs: object
) -> None:
    """Verify that assignment rejects invalid preprocessing collections.

    Args:
        dataset: In-memory dataset fixture for this test module.
        invalid_configs: Candidate collection containing invalid input.
    """
    experiment = Experiment(dataset=dataset)

    with pytest.raises(ValueError):
        experiment.preprocessing_configs = invalid_configs  # type: ignore[assignment]

    assert experiment.preprocessing_configs == []


def test_add_processing(dataset: Dataset, preprocessing_config: PreprocessingConfig) -> None:
    """Verify that adding a configuration makes it available to the experiment.

    Args:
        dataset: In-memory dataset fixture for this test module.
        preprocessing_config: Primary preprocessing configuration fixture.
    """
    experiment = Experiment(dataset=dataset)

    experiment.add_preprocessing_config(preprocessing_config)

    assert experiment.preprocessing_configs == [preprocessing_config]


@pytest.mark.parametrize("invalid_config", [42, "invalid", None, []])
def test_add_invalid_processing(dataset: Dataset, invalid_config: object) -> None:
    """Verify that adding an invalid configuration raises a validation error.

    Args:
        dataset: In-memory dataset fixture for this test module.
        invalid_config: Object that cannot be added as a preprocessing configuration.
    """
    experiment = Experiment(dataset=dataset)

    with pytest.raises(ValueError):
        experiment.add_preprocessing_config(invalid_config)  # type: ignore[arg-type]

    assert experiment.preprocessing_configs == []


def test_remove_existing_processing(dataset: Dataset, preprocessing_config: PreprocessingConfig) -> None:
    """Verify that removing an existing configuration returns True.

    Args:
        dataset: In-memory dataset fixture for this test module.
        preprocessing_config: Primary preprocessing configuration fixture.
    """
    experiment = Experiment(
        dataset=dataset,
        preprocessing_configs=[preprocessing_config]
    )

    result = experiment.remove_preprocessing_config(preprocessing_config)

    assert result is True
    assert experiment.preprocessing_configs == []


def test_remove_nonexistent_processing(
    dataset: Dataset, preprocessing_config: PreprocessingConfig, second_preprocessing_config: PreprocessingConfig
) -> None:
    """Verify that removing an absent configuration leaves the collection intact.

    Args:
        dataset: In-memory dataset fixture for this test module.
        preprocessing_config: Primary preprocessing configuration fixture.
        second_preprocessing_config: A different preprocessing configuration for comparison.
    """
    experiment = Experiment(
        dataset=dataset,
        preprocessing_configs=[preprocessing_config]
    )

    result = experiment.remove_preprocessing_config(second_preprocessing_config)

    assert result is False
    assert experiment.preprocessing_configs == [preprocessing_config]


def test_remove_invalid_processing(dataset: Dataset, preprocessing_config: PreprocessingConfig) -> None:
    """Verify that removing an object of the wrong type raises a validation error.

    Args:
        dataset: In-memory dataset fixture for this test module.
        preprocessing_config: Primary preprocessing configuration fixture.
    """
    experiment = Experiment(
        dataset=dataset,
        preprocessing_configs=[preprocessing_config]
    )

    with pytest.raises(ValueError):
        experiment.remove_preprocessing_config("invalid")  # type: ignore[arg-type]

    assert experiment.preprocessing_configs == [preprocessing_config]


def test_preprocessing_configs_constructor_copies_list(
    dataset: Dataset, preprocessing_config: PreprocessingConfig
) -> None:
    """Verify that changing the constructor's input list does not affect the experiment.

    Args:
        dataset: In-memory dataset fixture for this test module.
        preprocessing_config: Primary preprocessing configuration fixture.
    """
    configs = [preprocessing_config]

    experiment = Experiment(
        dataset=dataset,
        preprocessing_configs=configs
    )

    configs.clear()

    assert experiment.preprocessing_configs == [preprocessing_config]


def test_preprocessing_configs_setter_copies_list(
    dataset: Dataset, preprocessing_config: PreprocessingConfig
) -> None:
    """Verify that changing the setter's input list does not affect the experiment.

    Args:
        dataset: In-memory dataset fixture for this test module.
        preprocessing_config: Primary preprocessing configuration fixture.
    """
    experiment = Experiment(dataset=dataset)
    configs = [preprocessing_config]

    experiment.preprocessing_configs = configs
    configs.clear()

    assert experiment.preprocessing_configs == [preprocessing_config]


def test_preprocessing_configs_getter_returns_copy(
    dataset: Dataset, preprocessing_config: PreprocessingConfig
) -> None:
    """Verify that editing a retrieved list cannot change stored configurations.

    Args:
        dataset: In-memory dataset fixture for this test module.
        preprocessing_config: Primary preprocessing configuration fixture.
    """
    experiment = Experiment(
        dataset=dataset,
        preprocessing_configs=[preprocessing_config]
    )

    returned_configs = experiment.preprocessing_configs
    returned_configs.clear()

    assert experiment.preprocessing_configs == [preprocessing_config]


def test_invalid_assignment_preserves_existing_configs(
    dataset: Dataset, preprocessing_config: PreprocessingConfig
) -> None:
    """Verify that invalid replacement leaves the previous configuration list intact.

    Args:
        dataset: In-memory dataset fixture for this test module.
        preprocessing_config: Primary preprocessing configuration fixture.
    """
    experiment = Experiment(
        dataset=dataset,
        preprocessing_configs=[preprocessing_config]
    )

    with pytest.raises(ValueError):
        experiment.preprocessing_configs = ["invalid"]  # type: ignore[list-item]

    assert experiment.preprocessing_configs == [preprocessing_config]


def test_multiple_preprocessing_configs(
    dataset: Dataset, preprocessing_config: PreprocessingConfig, second_preprocessing_config: PreprocessingConfig
) -> None:
    """Verify that the experiment can retain multiple preprocessing configurations.

    Args:
        dataset: In-memory dataset fixture for this test module.
        preprocessing_config: Primary preprocessing configuration fixture.
        second_preprocessing_config: A different preprocessing configuration for comparison.
    """
    experiment = Experiment(dataset=dataset)

    experiment.add_preprocessing_config(preprocessing_config)
    experiment.add_preprocessing_config(second_preprocessing_config)

    assert experiment.preprocessing_configs == [
        preprocessing_config,
        second_preprocessing_config
    ]
