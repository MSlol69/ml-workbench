import pytest

from backend.ml_engine.models.model_config import ModelConfig
from sklearn.linear_model import LinearRegression
from sklearn.linear_model import LogisticRegression
from sklearn.base import BaseEstimator

@pytest.fixture
def linear_regression():
    return LinearRegression()

@pytest.fixture
def logistic_regression():
    return LogisticRegression()

def test_init_linear_regression(linear_regression):
    config = ModelConfig(linear_regression, name="test_LinearRegression")
    assert config.name == "test_LinearRegression"
    assert config.model == linear_regression

def test_init_logistic_regression(logistic_regression):
    config = ModelConfig(logistic_regression, name="test_LogisticRegression")
    assert config.name == "test_LogisticRegression"
    assert config.model == logistic_regression

def test_change_model(linear_regression, logistic_regression):
    config = ModelConfig(linear_regression, name="test_LinearRegression")
    config.model = logistic_regression
    assert config.model == logistic_regression

def test_invalid_init(linear_regression):
    with pytest.raises(ValueError):
        config = ModelConfig("linear_regression", name="test_LinearRegression")
    with pytest.raises(ValueError):
        config = ModelConfig(1, name="test_LinearRegression")
    with pytest.raises(ValueError):
        config = ModelConfig(True, name="test_LinearRegression")
    with pytest.raises(ValueError):
        config = ModelConfig(BaseEstimator(), name="test_LinearRegression")

def test_change_model_invalid(linear_regression, logistic_regression):
    config = ModelConfig(linear_regression, name="test_LinearRegression")
    with pytest.raises(ValueError):
        config.model = "logistic_regression"
    with pytest.raises(ValueError):
        config.model = 1
    with pytest.raises(ValueError):
        config.model = True
    with pytest.raises(ValueError):
        config.model = BaseEstimator()
    #Type stays the same
    assert config.model == linear_regression