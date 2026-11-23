import io

import pandas as pd
from sklearn.linear_model import LogisticRegression, LinearRegression
from sklearn.neighbors import KNeighborsClassifier
from sklearn.preprocessing import OneHotEncoder, OrdinalEncoder
from sklearn.svm import SVC
from sklearn.utils.validation import check_is_fitted
from sklearn.exceptions import NotFittedError
from backend.ml_engine.datasets.dataset import Dataset
from backend.ml_engine.experiments.experiment_result import ExperimentResult
from backend.ml_engine.experiments.experiment import Experiment
from backend.ml_engine.experiments.experiment_runner import ExperimentRunner
import pytest
from backend.ml_engine.models.model_config import ModelConfig
from backend.ml_engine.preprocessing.preprocessing_config import PreprocessingConfig
from sklearn.datasets import load_breast_cancer
from sklearn.metrics import f1_score
from sklearn.metrics import mean_absolute_error, r2_score, root_mean_squared_error

@pytest.fixture
def dataset() -> Dataset:
    data = load_breast_cancer(as_frame=True)
    df = data.frame
    csv_file = io.StringIO(df.to_csv(index=False))
    csv_file.seek(0)
    dataset = Dataset(file=csv_file, name="test_dataset")
    dataset.set_y_label("target")
    return dataset

@pytest.fixture
def models() -> list[ModelConfig]:
    logistic_regression_model = ModelConfig(name="logistic_regression", model=LogisticRegression())
    knn = ModelConfig(name="knn", model=KNeighborsClassifier())
    svm = ModelConfig(name="svm", model=SVC())
    return [logistic_regression_model, knn, svm]

@pytest.fixture
def preprocessing_configs() -> list[PreprocessingConfig]:
    config_one = PreprocessingConfig(name="config_one",
                                     numerical_scaler="StandardScaler",
                                     categorical_encoding="OneHotEncoder",)
    config_two = PreprocessingConfig(name="config_two",
                                     numerical_scaler="MinMaxScaler",
                                     categorical_encoding="OrdinalEncoder",)
    return [config_one, config_two]

@pytest.fixture
def experiment(models, preprocessing_configs, dataset):
    return Experiment(name="test_experiment",
                      test_size=0.2,
                      random_state=42,
                      models=models,
                      preprocessing_configs=preprocessing_configs,
                      dataset=dataset)

def test_experiment_structural(experiment):
    runner = ExperimentRunner(experiment)
    original_model = experiment.models[0].model
    results = runner.run_experiment()
    combinations = {
        (result.model_name, result.preprocessing_name)
        for result in results
    }
    #correct types
    assert isinstance(results, list)
    for result in results:
        assert isinstance(result, ExperimentResult)

    #loop combinations work as intended
    assert len(results) == 6
    assert combinations == {("logistic_regression", "config_one"),
                            ("logistic_regression", "config_two"),
                            ("knn", "config_one"),
                            ("knn", "config_two"),
                            ("svm", "config_one"),
                            ("svm", "config_two")}

    #fitting works correctly
    for result in results:
        check_is_fitted(result.pipeline)

    #original model independence
    with pytest.raises(NotFittedError):
        check_is_fitted(original_model)


def test_independent_pipelines(experiment):
    results = ExperimentRunner(experiment).run_experiment()

    pipelines = [result.pipeline for result in results]
    models = [pipeline.named_steps["model"] for pipeline in pipelines]
    preprocessors = [
        pipeline.named_steps["preprocessing"]
        for pipeline in pipelines
    ]

    assert len({id(p) for p in pipelines}) == len(pipelines)
    assert len({id(m) for m in models}) == len(models)
    assert len({id(p) for p in preprocessors}) == len(preprocessors)

def test_get_column_types():
    X = pd.DataFrame({
        "age": [20, 30, 40],
        "income": [40000.0, 50000.0, 60000.0],
        "degree": ["Bachelor", "Master", "Bachelor"],
        "city": pd.Categorical(["Berlin", "Munich", "Berlin"])
    })

    columns = ExperimentRunner._get_column_types(X)

    assert columns == {
        "numerical": ["age", "income"],
        "categorical": ["degree", "city"]
    }

def test_experiment_does_not_modify_dataset(experiment):
    original_data = experiment.dataset.data.copy(deep=True)

    ExperimentRunner(experiment).run_experiment()

    pd.testing.assert_frame_equal(
        experiment.dataset.data,
        original_data
    )


@pytest.mark.parametrize(
    "invalid_type",
    [
        10,
        "experiment",
        True,
        LogisticRegression()
    ]
)
def test_invalid_experiment_type(invalid_type):
    with pytest.raises(TypeError):
        ExperimentRunner(invalid_type)

def test_no_models(experiment):
    experiment.models = []
    with pytest.raises(ValueError):
        ExperimentRunner(experiment).run_experiment()

def test_no_preprocessing_config(experiment):
    experiment.preprocessing_configs = []
    runner = ExperimentRunner(experiment)
    results = runner.run_experiment()
    combinations = {
        (result.model_name, result.preprocessing_name)
        for result in results
    }
    assert isinstance(results, list)
    assert len(results) == 3
    for result in results:
        assert isinstance(result, ExperimentResult)

    assert combinations == {("logistic_regression", "empty_config"),
                            ("knn", "empty_config"),
                            ("svm", "empty_config")
                            }
    for result in results:
        check_is_fitted(result.pipeline)

def test_model_type(experiment):
    runner = ExperimentRunner(experiment)
    assert runner.check_model_type() == "classification"

    runner.experiment.add_model(ModelConfig(model=LinearRegression()))
    with pytest.raises(TypeError):
        runner.check_model_type()

def test_run_experiment_rejects_mixed_model_types(experiment):
    runner = ExperimentRunner(experiment)
    runner.experiment.add_model(ModelConfig(model=LinearRegression()))

    with pytest.raises(TypeError, match="Not all models are of the same type"):
        runner.run_experiment()



def test_trained_pipelines_can_predict(experiment):
    results = ExperimentRunner(experiment).run_experiment()
    _, X_test, _, y_test = experiment.split_data()

    for result in results:
        predictions = result.pipeline.predict(X_test)

        assert len(predictions) == len(y_test)
        assert set(predictions).issubset(set(y_test))

        expected_f1 = f1_score(
            y_test,
            predictions,
            average="macro",
            zero_division=0,
        )
        assert result.metrics["f1score"] == pytest.approx(expected_f1)

def test_run_experiment_stores_regression_metrics():
    dataset = Dataset(
        file=io.StringIO(
            "x,target\n"
            "0,1\n1,3\n2,4\n3,8\n4,7\n"
            "5,11\n6,12\n7,16\n8,15\n9,20\n"
        ),
        name="regression_test",
    )
    dataset.set_y_label("target")
    experiment = Experiment(
        dataset=dataset,
        models=[ModelConfig(name="linear_regression", model=LinearRegression())],
        test_size=0.3,
        random_state=42,
    )

    (result,) = ExperimentRunner(experiment).run_experiment()
    _, X_test, _, y_test = experiment.split_data()
    predictions = result.pipeline.predict(X_test)

    assert result.metrics == pytest.approx({
        "mean_absolute_error": mean_absolute_error(y_test, predictions),
        "root_mean_squared_error": root_mean_squared_error(y_test, predictions),
        "r2_score": r2_score(y_test, predictions),
    })