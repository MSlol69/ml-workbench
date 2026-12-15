from io import StringIO
import json
from math import sqrt

import pytest
from sklearn.linear_model import LinearRegression

from backend.ml_engine.datasets.dataset import Dataset
from backend.ml_engine.evaluation.evaluate import evaluate_models
from backend.ml_engine.experiments.experiment import Experiment
from backend.ml_engine.experiments.experiment_runner import ExperimentRunner
from backend.ml_engine.models.model_config import ModelConfig



def test_evaluate_classification_models() -> None:
    """Check classification metrics against independently calculated expected values."""
    y_true = ["A", "A", "B", "B", "C", "C"]
    y_pred = ["A", "B", "B", "B", "A", "A"]
    expected_accuracy = 0.5
    expected_precision = 1/3
    expected_recall = 0.5
    expected_f1 = 0.4
    metrics = evaluate_models(y_true, y_pred, model_type="classification")
    assert metrics["accuracy"] == pytest.approx(expected_accuracy)
    assert metrics["precision"] == pytest.approx(expected_precision)
    assert metrics["recall"] == pytest.approx(expected_recall)
    assert metrics["f1score"] == pytest.approx(expected_f1)



def test_evaluate_regression_models() -> None:
    """Check regression metrics against independently calculated expected values."""
    y_true = [1, 2, 3, 4]
    y_pred = [1, 2, 2, 5]
    metrics = evaluate_models(y_true, y_pred, model_type="regression")
    assert metrics["mean_absolute_error"] == pytest.approx(0.5)
    assert metrics["root_mean_squared_error"] == pytest.approx(sqrt(0.5))
    assert metrics["r2_score"] == pytest.approx(0.6)


@pytest.mark.filterwarnings("error")
def test_req_008_macro_scores_include_labels_with_zero_division() -> None:
    """Assign zero for labels absent from either observed or predicted values."""
    metrics = evaluate_models(
        ["A", "A", "A", "B", "B", "B"],
        ["A", "A", "C", "C", "C", "A"],
        model_type="classification",
    )

    # Only A contributes to any macro average: two of three observed/predicted A labels match.
    assert metrics["accuracy"] == pytest.approx(1 / 3)
    assert metrics["precision"] == pytest.approx(2 / 9)
    assert metrics["recall"] == pytest.approx(2 / 9)
    assert metrics["f1score"] == pytest.approx(2 / 9)


def test_req_009_two_holdout_rows_can_produce_negative_r_squared() -> None:
    """Distinguish a valid negative R-squared score from an unavailable score."""
    metrics = evaluate_models([0, 2], [2, 0], model_type="regression")

    assert metrics["mean_absolute_error"] == pytest.approx(2.0)
    assert metrics["root_mean_squared_error"] == pytest.approx(2.0)
    assert metrics["r2_score"] == pytest.approx(-3.0)


@pytest.mark.filterwarnings("error")
@pytest.mark.parametrize(
    ("observed", "predicted", "expected_mae", "expected_rmse"),
    [
        ([3.0], [1.0], 2.0, 2.0),
        ([4.0, 4.0], [4.0, 4.0], 0.0, 0.0),
        ([4.0, 4.0], [3.0, 4.0], 0.5, sqrt(0.5)),
        ([0.1, 0.1, 0.1], [0.1, 0.1, 0.1], 0.0, 0.0),
        ([1e200, -1e200], [1e200, -1e200], 0.0, 0.0),
    ],
    ids=["one-row", "constant-perfect", "constant-imperfect", "decimal-constant", "r2-overflow"],
)
def test_req_009_unavailable_r_squared_preserves_valid_errors(
    observed: list[float], predicted: list[float], expected_mae: float, expected_rmse: float
) -> None:
    """Keep independently meaningful losses and serialize unavailable R-squared as null.

    Args:
        observed: Held-out targets for which R-squared cannot be computed reliably.
        predicted: Candidate predictions in holdout order.
        expected_mae: Independently calculated mean absolute error.
        expected_rmse: Independently calculated root mean squared error.
    """
    metrics = evaluate_models(observed, predicted, model_type="regression")

    assert metrics["r2_score"] is None
    assert metrics["mean_absolute_error"] == pytest.approx(expected_mae)
    assert metrics["root_mean_squared_error"] == pytest.approx(expected_rmse)
    assert json.loads(json.dumps(metrics, allow_nan=False)) == metrics


@pytest.mark.filterwarnings("error")
def test_req_009_rejects_nonfinite_regression_error_metrics() -> None:
    """Reject regression scores when finite predictions make squared errors overflow."""
    with pytest.raises(ValueError, match="Regression error metrics must be finite"):
        evaluate_models([1.0, 2.0], [1e200, -1e200], model_type="regression")


@pytest.mark.filterwarnings("error")
@pytest.mark.parametrize(
    ("csv_text", "test_size"),
    [("x,target\n1,2\n2,4\n3,6\n", 0.25), ("x,target\n1,4\n2,4\n3,4\n4,4\n", 0.5)],
    ids=["one-row-holdout", "constant-holdout"],
)
def test_req_009_runner_preserves_results_with_unavailable_r_squared(
    csv_text: str, test_size: float
) -> None:
    """Keep a fitted candidate with valid losses when the holdout cannot support R-squared.

    Args:
        csv_text: Regression dataset with an exactly predictable target.
        test_size: Holdout fraction that yields one row or a constant target.
    """
    dataset = Dataset(StringIO(csv_text), name="regression")
    dataset.set_y_label("target")
    experiment = Experiment(
        dataset=dataset,
        models=[ModelConfig(name="linear", model=LinearRegression())],
        test_size=test_size,
        random_state=42,
    )

    result, = ExperimentRunner(experiment).run_experiment()

    assert result.metrics["mean_absolute_error"] == pytest.approx(0.0, abs=1e-12)
    assert result.metrics["root_mean_squared_error"] == pytest.approx(0.0, abs=1e-12)
    assert result.metrics["r2_score"] is None
