import pytest

from backend.ml_engine.models.model_config import ModelConfig
from sklearn.linear_model import LinearRegression
from sklearn.linear_model import LogisticRegression
from sklearn.base import BaseEstimator

@pytest.fixture
def linear_regression() -> LinearRegression:
    """Provide a scikit-learn regression estimator for model configuration tests.

    Returns:
        An unfitted linear regressor.
    """
    return LinearRegression()

@pytest.fixture
def logistic_regression() -> LogisticRegression:
    """Provide a scikit-learn classification estimator for model configuration tests.

    Returns:
        An unfitted logistic regression classifier.
    """
    return LogisticRegression()

def test_init_linear_regression(linear_regression: LinearRegression) -> None:
    """Verify that a regressor is retained in the model configuration.

    Args:
        linear_regression: Unfitted linear regression estimator fixture.
    """
    config = ModelConfig(linear_regression, name="test_LinearRegression")
    assert config.name == "test_LinearRegression"
    assert config.model == linear_regression

def test_init_logistic_regression(logistic_regression: LogisticRegression) -> None:
    """Verify that a classifier is retained in the model configuration.

    Args:
        logistic_regression: Unfitted logistic regression estimator fixture.
    """
    config = ModelConfig(logistic_regression, name="test_LogisticRegression")
    assert config.name == "test_LogisticRegression"
    assert config.model == logistic_regression

def test_change_model(linear_regression: LinearRegression, logistic_regression: LogisticRegression) -> None:
    """Verify that a valid estimator can replace the current one.

    Args:
        linear_regression: Unfitted linear regression estimator fixture.
        logistic_regression: Unfitted logistic regression estimator fixture.
    """
    config = ModelConfig(linear_regression, name="test_LinearRegression")
    config.model = logistic_regression
    assert config.model == logistic_regression

def test_invalid_init(linear_regression: LinearRegression) -> None:
    """Verify that construction rejects objects that are not estimators.

    Args:
        linear_regression: Unfitted linear regression estimator fixture.
    """
    with pytest.raises(ValueError):
        config = ModelConfig("linear_regression", name="test_LinearRegression")  # type: ignore[arg-type]
    with pytest.raises(ValueError):
        config = ModelConfig(1, name="test_LinearRegression")  # type: ignore[arg-type]
    with pytest.raises(ValueError):
        config = ModelConfig(True, name="test_LinearRegression")  # type: ignore[arg-type]
    with pytest.raises(ValueError):
        config = ModelConfig(BaseEstimator(), name="test_LinearRegression")

def test_change_model_invalid(linear_regression: LinearRegression, logistic_regression: LogisticRegression) -> None:
    """Verify that a rejected replacement leaves the original estimator intact.

    Args:
        linear_regression: Unfitted linear regression estimator fixture.
        logistic_regression: Unfitted logistic regression estimator fixture.
    """
    config = ModelConfig(linear_regression, name="test_LinearRegression")
    with pytest.raises(ValueError):
        config.model = "logistic_regression"  # type: ignore[assignment]
    with pytest.raises(ValueError):
        config.model = 1  # type: ignore[assignment]
    with pytest.raises(ValueError):
        config.model = True  # type: ignore[assignment]
    with pytest.raises(ValueError):
        config.model = BaseEstimator()
    assert config.model == linear_regression