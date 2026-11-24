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
import logging
from sklearn.pipeline import Pipeline
from backend.ml_engine.experiments import experiment_runner as runner_module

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

    # --------------------------------------------------
    # ExperimentRunner failure handling
    # --------------------------------------------------

    def make_mock_result(model, preprocessing_config):
        """Create an ExperimentResult without fitting the model."""
        return ExperimentResult(
            model_name=model.name,
            preprocessing_name=preprocessing_config.name,
            pipeline=Pipeline([("model", model.model)]),
            metrics={"accuracy": 0.85},
        )

    @pytest.mark.parametrize(
        "failed_pair",
        [
            ("logistic_regression", "config_one"),  # First
            ("knn", "config_one"),  # Middle
            ("svm", "config_two"),  # Last
        ],
    )
    def test_failed_combination_does_not_stop_experiment(
            experiment, monkeypatch, caplog, failed_pair
    ):
        runner = ExperimentRunner(experiment)
        attempted = []

        def fake_run_combination(model, preprocessing_config, *args):
            pair = (model.name, preprocessing_config.name)
            attempted.append(pair)

            if pair == failed_pair:
                raise ValueError("Simulated training failure")

            return make_mock_result(model, preprocessing_config)

        monkeypatch.setattr(
            runner, "_run_combination", fake_run_combination
        )

        with caplog.at_level(logging.ERROR):
            results = runner.run_experiment()

        expected_pairs = [
            (model.name, config.name)
            for model in experiment.models
            for config in experiment.preprocessing_configs
        ]

        successful_pairs = [
            (result.model_name, result.preprocessing_name)
            for result in results
        ]

        # Every combination was attempted, even after a failure.
        assert attempted == expected_pairs

        # Only the failed combination is excluded.
        assert len(results) == 5
        assert successful_pairs == [
            pair for pair in expected_pairs if pair != failed_pair
        ]

        assert all(isinstance(r, ExperimentResult) for r in results)

        failure_logs = [
            record
            for record in caplog.records
            if "Model combination failed" in record.getMessage()
        ]

        assert len(failure_logs) == 1
        assert failed_pair[0] in failure_logs[0].getMessage()
        assert failed_pair[1] in failure_logs[0].getMessage()
        assert failure_logs[0].exc_info is not None

    def test_all_combinations_fail(
            experiment, monkeypatch, caplog
    ):
        runner = ExperimentRunner(experiment)
        attempted = []

        def always_fail(model, preprocessing_config, *args):
            attempted.append(
                (model.name, preprocessing_config.name)
            )
            raise ValueError("Simulated failure")

        monkeypatch.setattr(
            runner, "_run_combination", always_fail
        )

        with caplog.at_level(logging.ERROR):
            with pytest.raises(
                    RuntimeError,
                    match="No successful combinations found",
            ):
                runner.run_experiment()

        # The runner should try every combination before raising.
        assert len(attempted) == 6
        assert len(set(attempted)) == 6

        failure_logs = [
            record
            for record in caplog.records
            if "Model combination failed" in record.getMessage()
        ]

        assert len(failure_logs) == 6
        assert all(
            record.exc_info is not None for record in failure_logs
        )

    def test_real_model_fitting_failure_is_skipped(
            experiment, caplog
    ):
        """
        A real scikit-learn fit failure should not stop
        another valid model from training.
        """
        experiment.models = [
            ModelConfig(
                name="invalid_logistic_regression",
                model=LogisticRegression(C=-1),
            ),
            ModelConfig(
                name="knn",
                model=KNeighborsClassifier(),
            ),
        ]

        experiment.preprocessing_configs = [
            PreprocessingConfig(
                name="standard",
                numerical_scaler="StandardScaler",
            )
        ]

        runner = ExperimentRunner(experiment)

        with caplog.at_level(logging.ERROR):
            results = runner.run_experiment()

        assert len(results) == 1
        assert results[0].model_name == "knn"
        assert results[0].preprocessing_name == "standard"

        # The surviving pipeline must actually be fitted.
        check_is_fitted(results[0].pipeline)

        assert any(
            "invalid_logistic_regression" in record.getMessage()
            for record in caplog.records
        )

def test_pipeline_construction_failure_is_skipped(
        experiment, monkeypatch, caplog
):
    """
    Fail while constructing the first preprocessing pipeline.
    The second configuration should still succeed.
    """
    experiment.models = [
        ModelConfig(
            name="knn",
            model=KNeighborsClassifier(),
        )
    ]

    original_build_pipeline = runner_module.build_pipeline

    def patched_build_pipeline(config, columns):
        if config.name == "config_one":
            raise ValueError("Simulated pipeline construction failure")

        return original_build_pipeline(config, columns)

    monkeypatch.setattr(
        runner_module,
        "build_pipeline",
        patched_build_pipeline,
    )

    runner = ExperimentRunner(experiment)

    with caplog.at_level(logging.ERROR):
        results = runner.run_experiment()

    assert len(results) == 1
    assert results[0].model_name == "knn"
    assert results[0].preprocessing_name == "config_two"

    check_is_fitted(results[0].pipeline)

    assert any(
        "config_one" in record.getMessage()
        for record in caplog.records
    )

def test_invalid_experiment_setup_is_not_suppressed(
        experiment, monkeypatch
):
    """
    Experiment-level errors should propagate rather than
    being treated as individual combination failures.
    """
    runner = ExperimentRunner(experiment)

    def broken_split():
        raise ValueError("Dataset splitting failed")

    monkeypatch.setattr(
        experiment,
        "split_data",
        broken_split,
    )

    with pytest.raises(
            ValueError,
            match="Dataset splitting failed",
    ):
        runner.run_experiment()
