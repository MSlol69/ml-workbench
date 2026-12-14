from backend.ml_engine.evaluation.evaluate import evaluate_models
import pytest
from math import sqrt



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
