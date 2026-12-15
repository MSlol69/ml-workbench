import io
from typing import NoReturn

import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.linear_model import LogisticRegression, LinearRegression
from sklearn.neighbors import KNeighborsClassifier
from sklearn.svm import SVC
from sklearn.utils import Bunch
from sklearn.utils.validation import check_is_fitted
from sklearn.exceptions import NotFittedError
from backend.ml_engine.datasets.dataset import Dataset
from backend.ml_engine.experiments.experiment_result import ExperimentResult
from backend.ml_engine.experiments.experiment import Experiment
from backend.ml_engine.experiments.experiment_runner import ExperimentRunner
import pytest
from backend.ml_engine.models.model_config import ModelConfig
from backend.ml_engine.preprocessing.preprocessing_config import PreprocessingConfig
from backend.ml_engine.preprocessing.pipeline_builder import build_pipeline
from sklearn.datasets import load_breast_cancer
from sklearn.metrics import f1_score
from sklearn.metrics import mean_absolute_error, r2_score, root_mean_squared_error
import logging
from sklearn.pipeline import Pipeline
from backend.ml_engine.experiments import experiment_runner as runner_module

@pytest.fixture
def dataset() -> Dataset:
    """Create a binary classification dataset from scikit-learn's bundled data.

    Returns:
        The dataset with its target selected.
    """
    data = load_breast_cancer(as_frame=True)
    assert isinstance(data, Bunch)
    df = data.frame
    csv_file = io.StringIO(df.to_csv(index=False))
    csv_file.seek(0)
    dataset = Dataset(file=csv_file, name="test_dataset")
    dataset.set_y_label("target")
    return dataset

@pytest.fixture
def models() -> list[ModelConfig]:
    """Provide classifiers with distinct names for candidate comparisons.

    Returns:
        The model configurations used by the runner fixture.
    """
    logistic_regression_model = ModelConfig(name="logistic_regression", model=LogisticRegression(max_iter=1000))
    knn = ModelConfig(name="knn", model=KNeighborsClassifier())
    svm = ModelConfig(name="svm", model=SVC())
    return [logistic_regression_model, knn, svm]

@pytest.fixture
def preprocessing_configs() -> list[PreprocessingConfig]:
    """Provide distinct preprocessing configurations for combination tests.

    Returns:
        The preprocessing configurations used by the runner fixture.
    """
    config_one = PreprocessingConfig(name="config_one",
                                     numerical_scaler="StandardScaler",
                                     categorical_encoding="OneHotEncoder",)
    config_two = PreprocessingConfig(name="config_two",
                                     numerical_scaler="MinMaxScaler",
                                     categorical_encoding="OrdinalEncoder",)
    return [config_one, config_two]

@pytest.fixture
def experiment(
    models: list[ModelConfig], preprocessing_configs: list[PreprocessingConfig], dataset: Dataset
) -> Experiment:
    """Build a runner-ready experiment with deterministic split settings.

    Args:
        models: Candidate classifier configurations for the run.
        preprocessing_configs: Candidate preprocessing configurations for the run.
        dataset: In-memory dataset fixture for this test module.

    Returns:
        The experiment containing the supplied dataset and candidates.
    """
    return Experiment(name="test_experiment",
                      test_size=0.2,
                      random_state=42,
                      models=models,
                      preprocessing_configs=preprocessing_configs,
                      dataset=dataset)

def test_experiment_structural(experiment: Experiment) -> None:
    """Verify that the runner returns fitted results for every candidate combination.

    Args:
        experiment: Configured experiment fixture for the scenario.
    """
    runner = ExperimentRunner(experiment)
    original_model = experiment.models[0].model
    results = runner.run_experiment()
    combinations = {
        (result.model_name, result.preprocessing_name)
        for result in results
    }
    assert isinstance(results, list)
    for result in results:
        assert isinstance(result, ExperimentResult)

    assert len(results) == 6
    assert combinations == {("logistic_regression", "config_one"),
                            ("logistic_regression", "config_two"),
                            ("knn", "config_one"),
                            ("knn", "config_two"),
                            ("svm", "config_one"),
                            ("svm", "config_two")}

    for result in results:
        check_is_fitted(result.pipeline)

    # Fitting cloned estimators must leave the original candidate available for another run.
    with pytest.raises(NotFittedError):
        check_is_fitted(original_model)


def test_independent_pipelines(experiment: Experiment) -> None:
    """Verify that each result owns a distinct pipeline.

    Args:
        experiment: Configured experiment fixture for the scenario.
    """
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

def test_get_column_types() -> None:
    """Verify that numeric, string, category, and boolean features are grouped correctly."""
    X = pd.DataFrame({
        "age": [20, 30, 40],
        "income": [40000.0, 50000.0, 60000.0],
        "degree": ["Bachelor", "Master", "Bachelor"],
        "city": pd.Categorical(["Berlin", "Munich", "Berlin"]),
        "comment": pd.Series(["A", "B", "C"], dtype="string"),
        "employed": [True, False, True],
    })

    columns = ExperimentRunner._get_column_types(X)

    assert columns == {
        "numerical": ["age", "income"],
        "categorical": ["degree", "city", "comment", "employed"],
    }


@pytest.mark.parametrize(
    "column_name, values",
    [
        (
            "start_date",
            pd.to_datetime([
                "2026-01-01",
                "2026-01-02",
                "2026-01-03",
            ]),
        ),
        (
            "duration",
            pd.to_timedelta([1, 2, 3], unit="D"),
        ),
    ],
)
def test_get_column_types_unsupported(
    column_name: str, values: pd.DatetimeIndex | pd.TimedeltaIndex
) -> None:
    """Verify that an unsupported dtype is reported by its column name.

    Args:
        column_name: Name assigned to the unsupported feature.
        values: Values with the unsupported dtype.
    """
    X = pd.DataFrame({
        "age": [20, 30, 40],
        column_name: values,
    })

    with pytest.raises(
        ValueError,
        match="Not all columns can be resolved",
    ) as exc_info:
        ExperimentRunner._get_column_types(X)

    assert column_name in str(exc_info.value)


def test_get_column_types_multiple_unsupported() -> None:
    """Verify that the error identifies every unsupported column."""
    X = pd.DataFrame({
        "age": [20, 30, 40],
        "employed": [True, False, True],
        "start_date": pd.to_datetime([
            "2026-01-01",
            "2026-01-02",
            "2026-01-03",
        ]),
        "duration": pd.to_timedelta([1, 2, 3], unit="D"),
    })

    with pytest.raises(ValueError) as exc_info:
        ExperimentRunner._get_column_types(X)

    error_message = str(exc_info.value)

    assert "start_date" in error_message
    assert "duration" in error_message
    assert "age" not in error_message
    assert "employed" not in error_message


def test_experiment_does_not_modify_dataset(experiment: Experiment) -> None:
    """Verify that training leaves the dataset's source frame intact.

    Args:
        experiment: Configured experiment fixture for the scenario.
    """
    dataset = experiment.dataset
    assert dataset is not None
    original_data = dataset.data.copy(deep=True)

    ExperimentRunner(experiment).run_experiment()

    pd.testing.assert_frame_equal(
        dataset.data,
        original_data
    )


@pytest.mark.parametrize(
    "invalid_type",
    [
        10,
        "experiment",
        True,
        LogisticRegression(max_iter=1000)
    ]
)
def test_invalid_experiment_type(invalid_type: object) -> None:
    """Verify that constructing a runner requires an Experiment instance.

    Args:
        invalid_type: Object passed in place of an Experiment.
    """
    with pytest.raises(TypeError):
        ExperimentRunner(invalid_type)  # type: ignore[arg-type]

def test_no_models(experiment: Experiment) -> None:
    """Verify that running an experiment without models raises a validation error.

    Args:
        experiment: Configured experiment fixture for the scenario.
    """
    experiment.models = []
    with pytest.raises(ValueError):
        ExperimentRunner(experiment).run_experiment()

def test_no_preprocessing_config(experiment: Experiment) -> None:
    """Verify that an experiment with no preprocessing configuration uses the default.

    Args:
        experiment: Configured experiment fixture for the scenario.
    """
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

def test_model_type(experiment: Experiment) -> None:
    """Verify that the reported task follows the estimators in the experiment.

    Args:
        experiment: Configured experiment fixture for the scenario.
    """
    runner = ExperimentRunner(experiment)
    assert runner.check_model_type() == "classification"

    runner.experiment.add_model(ModelConfig(model=LinearRegression()))
    with pytest.raises(TypeError):
        runner.check_model_type()

def test_run_experiment_rejects_mixed_model_types(experiment: Experiment) -> None:
    """Verify that the run rejects mixed classifier and regressor candidates.

    Args:
        experiment: Configured experiment fixture for the scenario.
    """
    runner = ExperimentRunner(experiment)
    runner.experiment.add_model(ModelConfig(model=LinearRegression()))

    with pytest.raises(TypeError, match="Not all models are of the same type"):
        runner.run_experiment()



def test_trained_pipelines_can_predict(experiment: Experiment) -> None:
    """Verify that trained pipelines predict on the holdout and report the expected F1.

    Args:
        experiment: Configured experiment fixture for the scenario.
    """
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

def test_run_experiment_stores_regression_metrics() -> None:
    """Verify that the regression result records the expected holdout metrics."""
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

    def make_mock_result(
        model: ModelConfig, preprocessing_config: PreprocessingConfig
    ) -> ExperimentResult:
        """Create a synthetic result without fitting the model.

        Args:
            model: Model configuration for the candidate being simulated.
            preprocessing_config: Primary preprocessing configuration fixture.

        Returns:
            A result for the specified candidate pair with a fixture metric.
        """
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
            experiment: Experiment, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture, failed_pair: tuple[str, str]
    ) -> None:
        """Verify that a failed combination is logged and skipped while later combinations run.

        Args:
            experiment: Configured experiment fixture for the scenario.
            monkeypatch: Pytest fixture used to inject the simulated failure.
            caplog: Pytest fixture used to inspect logged failures.
            failed_pair: Model and preprocessing names for the combination that should fail.
        """
        runner = ExperimentRunner(experiment)
        attempted = []

        def fake_run_combination(
            model: ModelConfig, preprocessing_config: PreprocessingConfig, *args: object
        ) -> ExperimentResult:
            """Record candidate attempts and simulate failure for the selected pair.

            Args:
                model: Model configuration for the candidate being simulated.
                preprocessing_config: Primary preprocessing configuration fixture.
                *args: Remaining runner inputs, which the simulated fit never uses.

            Returns:
                A synthetic result for a successful combination.

            Raises:
                ValueError: This is the pair selected to fail.
            """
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
            experiment: Experiment, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
    ) -> None:
        """Verify that the runner logs every failure before reporting that no candidate succeeded.

        Args:
            experiment: Configured experiment fixture for the scenario.
            monkeypatch: Pytest fixture used to inject the simulated failure.
            caplog: Pytest fixture used to inspect logged failures.
        """
        runner = ExperimentRunner(experiment)
        attempted = []

        def always_fail(
            model: ModelConfig, preprocessing_config: PreprocessingConfig, *args: object
        ) -> None:
            """Record a candidate attempt and force it to fail.

            Args:
                model: Model configuration for the candidate being simulated.
                preprocessing_config: Primary preprocessing configuration fixture.
                *args: Remaining runner inputs, which the simulated fit never uses.

            Raises:
                ValueError: Every combination is configured to fail in this scenario.
            """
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
            experiment: Experiment, caplog: pytest.LogCaptureFixture
    ) -> None:
        """Verify that a real fit failure leaves the valid model's fitted result available.

        Args:
            experiment: Configured experiment fixture for the scenario.
            caplog: Pytest fixture used to inspect logged failures.
        """
        experiment.models = [
            ModelConfig(
                name="invalid_logistic_regression",
                model=LogisticRegression(max_iter=1000, C=-1),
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
        experiment: Experiment, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    """Verify that failing to build one preprocessing pipeline leaves other results available.

    Args:
        experiment: Configured experiment fixture for the scenario.
        monkeypatch: Pytest fixture used to inject the simulated failure.
        caplog: Pytest fixture used to inspect logged failures.
    """
    experiment.models = [
        ModelConfig(
            name="knn",
            model=KNeighborsClassifier(),
        )
    ]

    def patched_build_pipeline(
        config: PreprocessingConfig, columns: dict[str, list[str]]
    ) -> ColumnTransformer:
        """Fail construction for the first configuration and delegate the other configuration.

        Args:
            config: Preprocessing configuration provided to the pipeline builder.
            columns: Mapping of numeric and categorical feature names.

        Returns:
            The column transformer for a configuration allowed to succeed.

        Raises:
            ValueError: The selected configuration is set to fail.
        """
        if config.name == "config_one":
            raise ValueError("Simulated pipeline construction failure")

        return build_pipeline(config, columns)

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
        experiment: Experiment, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Verify that split failures propagate as experiment-level errors.

    Args:
        experiment: Configured experiment fixture for the scenario.
        monkeypatch: Pytest fixture used to inject the simulated failure.
    """
    runner = ExperimentRunner(experiment)

    def broken_split() -> NoReturn:
        """Simulate failure before any model combination can run.

        Raises:
            ValueError: The experiment's data split fails.
        """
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
