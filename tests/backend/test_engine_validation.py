"""Verify experiment-wide validation and independent target selection."""

import io

import pandas as pd
import pytest
from numpy.typing import ArrayLike
from sklearn.linear_model import LinearRegression
from sklearn.tree import DecisionTreeClassifier, DecisionTreeRegressor

from backend.ml_engine.datasets.dataset import Dataset
from backend.ml_engine.evaluation.evaluate import evaluate_models
from backend.ml_engine.experiments import experiment_runner
from backend.ml_engine.experiments.experiment import Experiment
from backend.ml_engine.experiments.experiment_runner import ExperimentRunner
from backend.ml_engine.models.model_config import ModelConfig
from backend.ml_engine.preprocessing.preprocessing_config import PreprocessingConfig


def _experiment(csv: str, *, classifier: bool = True) -> Experiment:
    """Create a modeled experiment on a small in-memory dataset."""
    dataset = Dataset(io.StringIO(csv), name="validation")
    dataset.set_y_label("target")
    model = DecisionTreeClassifier(random_state=7) if classifier else LinearRegression()
    return Experiment(dataset, test_size=0.5, models=[ModelConfig(model)])


@pytest.mark.parametrize(
    ("csv", "classifier", "message"),
    [
        ("feature,target\n1,0\n2,\n3,1\n4,0\n", True, "missing values"),
        ("target\n0\n0\n1\n1\n", True, "feature column"),
        ("feature,target\n,0\n,0\n,1\n,1\n", True, "observed feature values"),
        ("feature,target\n1,0.5\n2,1.5\n3,0.5\n4,1.5\n", True, "discrete class labels"),
        ("feature,target\n1,a\n2,b\n3,a\n4,b\n", False, "numeric target"),
        ("feature,target\n1,True\n2,False\n3,True\n4,False\n", False, "numeric target"),
        ("feature,target\n1,0\n2,inf\n3,-inf\n4,1\n", False, "finite values"),
        ("feature,target\n1,0\n2,inf\n3,-inf\n4,1\n", True, "finite values"),
        ("feature,target\n1,0\n2,0\n3,0\n4,0\n", True, "at least two classes"),
    ],
)
def test_req_002_003_invalid_targets_fail_before_training(
    csv: str, classifier: bool, message: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Check that experiment-wide errors never reach a candidate."""
    runner = ExperimentRunner(_experiment(csv, classifier=classifier))
    monkeypatch.setattr(runner, "_run_combination", lambda *args: pytest.fail("Attempted fit"))

    with pytest.raises(ValueError, match=message):
        runner.run_experiment()


@pytest.mark.parametrize(
    ("attribute", "value", "message"),
    [
        ("test_size", True, "test_size.*fraction"),
        ("test_size", "0.5", "test_size.*fraction"),
        ("test_size", 0, "test_size.*fraction"),
        ("test_size", 1, "test_size.*fraction"),
        ("test_size", float("nan"), "test_size.*fraction"),
        ("random_state", None, "random_state.*integer"),
        ("random_state", True, "random_state.*integer"),
        ("random_state", 1.5, "random_state.*integer"),
        ("random_state", -1, "random_state.*integer"),
        ("random_state", 2**32, "random_state.*integer"),
    ],
)
def test_req_006_invalid_split_settings(
    attribute: str, value: object, message: str
) -> None:
    """Reject invalid mutable split settings at execution time."""
    experiment = _experiment("feature,target\n1,0\n2,0\n3,1\n4,1\n")
    setattr(experiment, attribute, value)
    with pytest.raises(ValueError, match=message):
        ExperimentRunner(experiment).run_experiment()


@pytest.mark.parametrize("test_size", [0.2, 0.5, 0.8])
def test_req_006_rejects_split_with_a_singleton_class(test_size: float) -> None:
    """Reject class coverage that is impossible without duplicating a row."""
    experiment = _experiment("feature,target\n1,0\n2,0\n3,0\n4,0\n5,1\n")
    experiment.test_size = test_size
    with pytest.raises(ValueError, match="[Ss]tratif"):
        ExperimentRunner(experiment).run_experiment()


@pytest.mark.parametrize("positive_rows", [2, 10])
def test_req_006_imbalanced_stratification(positive_rows: int) -> None:
    """Require class coverage on both sides, even after proportional rounding."""
    csv = "feature,target\n" + "".join(
        f"{i},{int(i < positive_rows)}\n" for i in range(100)
    )
    experiment = _experiment(csv)
    experiment.test_size = 0.1
    if positive_rows == 2:
        with pytest.raises(ValueError, match="[Ss]tratif"):
            experiment.split_data()
        return

    X_train, X_test, y_train, y_test = experiment.split_data()
    assert y_train.value_counts().to_dict() == {0: 81, 1: 9}
    assert y_test.value_counts().to_dict() == {0: 9, 1: 1}
    assert X_train.columns.tolist() == X_test.columns.tolist() == ["feature"]
    assert set(X_train.index).isdisjoint(X_test.index)
    assert X_train.index.equals(y_train.index)
    assert X_test.index.equals(y_test.index)
    repeated = experiment.split_data()
    assert repeated[0].index.equals(X_train.index)
    assert repeated[1].index.equals(X_test.index)
    assert repeated[2].index.equals(y_train.index)
    assert repeated[3].index.equals(y_test.index)


def test_req_006_small_split_validation() -> None:
    """Validate too few rows and a holdout too small to contain both classes."""
    regression = _experiment("feature,target\n1,2.4\n", classifier=False)
    with pytest.raises(ValueError, match="train/test split"):
        regression.split_data()

    classification = _experiment("feature,target\n1,0\n2,0\n3,1\n4,1\n")
    classification.test_size = 0.2
    with pytest.raises(ValueError, match="[Ss]tratif"):
        classification.split_data()


def test_req_006_regression_does_not_stratify_integer_targets() -> None:
    """Allow regression targets with distinct values and a boundary seed."""
    experiment = _experiment("feature,target\n1,2\n2,4\n3,6\n4,8\n", classifier=False)
    experiment.random_state = 2**32 - 1
    _, X_test, _, y_test = experiment.split_data()
    assert len(X_test) == 2
    assert len(y_test) == 2
    assert len(ExperimentRunner(experiment).run_experiment()) == 1


def test_req_006_candidates_share_partitions_and_repeat_with_fixed_seeds(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Compare fitted statistics and scores across candidates and repeated runs."""
    # Powers of two give each subset a distinct sum, so equal means identify the same rows.
    csv = "feature,target\n" + "".join(f"{2**i},{i * 3}\n" for i in range(10))
    experiment = _experiment(csv, classifier=False)
    experiment.models = [ModelConfig(LinearRegression()), ModelConfig(DecisionTreeRegressor(random_state=7))]
    experiment.preprocessing_configs = [
        PreprocessingConfig(name="standard", numerical_scaler="StandardScaler"),
        PreprocessingConfig(name="minmax", numerical_scaler="MinMaxScaler"),
    ]
    train, _, _, test_targets = experiment.split_data()
    assert isinstance(train, pd.DataFrame)
    heldout_indices: list[list[object]] = []

    def observe_holdout(
        actual: pd.Series, predicted: ArrayLike, model_type: str
    ) -> dict[str, float | None]:
        """Record the evaluated rows and compute the real metrics."""
        heldout_indices.append(actual.index.tolist())
        return evaluate_models(actual, predicted, model_type)

    monkeypatch.setattr(experiment_runner, "evaluate_models", observe_holdout)
    runner = ExperimentRunner(experiment)
    first = runner.run_experiment()
    second = runner.run_experiment()

    assert len(first) == len(second) == 4
    assert heldout_indices == [test_targets.index.tolist()] * 8
    for candidate, repeated in zip(first, second, strict=True):
        assert candidate.metrics == pytest.approx(repeated.metrics)
        assert candidate.pipeline is not repeated.pipeline
        scaler = candidate.pipeline.named_steps.preprocessing.named_transformers_["numerical"].named_steps["scaler"]
        if candidate.preprocessing_name == "standard":
            assert scaler.mean_[0] == pytest.approx(train["feature"].mean())
        else:
            assert scaler.data_min_[0] == train["feature"].min()
            assert scaler.data_max_[0] == train["feature"].max()
    assert first[0].pipeline.named_steps.preprocessing is not first[2].pipeline.named_steps.preprocessing
    assert first[0].pipeline.named_steps.model is not first[1].pipeline.named_steps.model


def test_req_002_adr_012_runs_share_data_without_sharing_target() -> None:
    """Keep distinct per-run targets while preserving the original dataset."""
    dataset = Dataset(
        io.StringIO("number,label,feature\n0,a,1\n0,b,2\n1,a,3\n1,b,4\n"),
        name="shared",
    )
    before = dataset.data.copy()
    models = [ModelConfig(DecisionTreeClassifier(random_state=7))]
    number_run = Experiment(dataset, target="number", models=models, test_size=0.5)
    label_run = Experiment(dataset, target="label", models=models, test_size=0.5)

    # Keep both target columns usable as features for the other experiment.
    number_run.add_preprocessing_config(PreprocessingConfig(name="encode", categorical_encoding="OneHotEncoder"))
    for run, target in [(number_run, "number"), (label_run, "label"), (number_run, "number")]:
        _, X_test, _, y_test = run.split_data()
        assert target not in X_test.columns
        assert y_test.name == target
        assert len(ExperimentRunner(run).run_experiment()) == 1
        assert dataset.y_label is None
    pd.testing.assert_frame_equal(dataset.data, before)


@pytest.mark.parametrize(
    ("target", "message"), [(None, "No y_label selected"), ("absent", "does not exist")]
)
def test_req_002_missing_or_unknown_target(target: str | None, message: str) -> None:
    """Reject unselected or unknown targets before any candidate is attempted."""
    dataset = Dataset(io.StringIO("feature,target\n1,0\n2,1\n"), name="invalid")
    run = Experiment(dataset, target=target, models=[ModelConfig(DecisionTreeClassifier())])
    with pytest.raises(ValueError, match=message):
        ExperimentRunner(run).run_experiment()


def test_req_007_candidate_errors_do_not_log_dataset_contents(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    """Keep estimator exceptions containing private cell values out of logs."""
    runner = ExperimentRunner(_experiment("feature,target\n1,0\n2,0\n3,1\n4,1\n"))
    private_value = "PRIVATE_CELL_VALUE_9851"

    def fail(*args: object) -> None:
        raise ValueError(f"Invalid value in feature: {private_value}")

    monkeypatch.setattr(runner, "_run_combination", fail)
    with pytest.raises(RuntimeError, match="No successful combinations found"):
        runner.run_experiment()
    assert "Model combination failed" in caplog.text
    assert "ValueError" in caplog.text
    assert private_value not in caplog.text
