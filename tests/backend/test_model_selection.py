"""Verify REQ-014 and REQ-015 independently of the web application."""
from typing import ClassVar, Literal

import numpy as np
import pandas as pd
import pytest
from sklearn.base import BaseEstimator, TransformerMixin
from sklearn.linear_model import LinearRegression
from sklearn.neighbors import KNeighborsRegressor
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import FunctionTransformer
from sklearn.tree import DecisionTreeClassifier

from backend.ml_engine.experiments.experiment_result import CandidateFailure
from backend.ml_engine.experiments.model_selection import (
    SearchFailure, build_candidate_pipeline, evaluate_candidate, fit_candidate, make_cv_splits,
)
from backend.ml_engine.models.model_config import ModelConfig
from backend.ml_engine.preprocessing.preprocessing_config import PreprocessingConfig


class RecordedPreprocessing(TransformerMixin, BaseEstimator):
    """Record the exact samples used to learn each fold's centering statistic."""

    fit_samples: ClassVar[list[list[int]]] = []

    def fit(self, X: pd.DataFrame, y: pd.Series) -> "RecordedPreprocessing":
        """Learn the mean and record training sample identities for the test."""
        self.fit_samples.append(X.index.to_list())
        self.mean_ = float(X["feature"].mean())
        return self

    def transform(self, X: pd.DataFrame) -> pd.DataFrame:
        """Center either partition by the fitted training mean."""
        return X - self.mean_


def test_req014_reproducible_stratified_folds_and_unshuffled_seed() -> None:
    """Use every training sample once for validation and preserve both classes."""
    labels = pd.Series([0, 1] * 8)
    first = make_cv_splits(labels, "classification", 4, True, 27)
    second = make_cv_splits(labels, "classification", 4, True, 27)
    np.testing.assert_array_equal(np.concatenate([b for _, b in first]), np.concatenate([b for _, b in second]))
    assert sorted(np.concatenate([b for _, b in first])) == list(range(16))
    for training, validation in first:
        assert not set(training) & set(validation)
        assert labels.iloc[validation].value_counts().to_dict() == {0: 2, 1: 2}
    categorical = pd.Series(pd.Categorical(labels, categories=[0, 1, 2]))
    assert len(make_cv_splits(categorical, "classification", 4, True, 27)) == 4
    fixed = make_cv_splits(labels, "regression", 4, False, 27)
    np.testing.assert_array_equal(fixed[0][1], [0, 1, 2, 3])
    with pytest.raises(ValueError, match="class"):
        make_cv_splits(pd.Series([0, 0, 0, 1]), "classification", 2, True, 27)
    with pytest.raises(ValueError):
        make_cv_splits(labels, "regression", 17, False, 27)


def test_req014_fold_preprocessing_only_reads_fold_training_and_refits_once() -> None:
    """Prove sample isolation across CV folds and the later separate evaluation."""
    RecordedPreprocessing.fit_samples.clear()
    full = pd.DataFrame({"feature": [*range(12), 10_000, 20_000]})
    target = 2 * full["feature"] + 1
    train, labels = full.iloc[:12], target.iloc[:12]
    pipeline = Pipeline([("preprocessing", RecordedPreprocessing()), ("model", LinearRegression())])
    folds = make_cv_splits(labels, "regression", 3, True, 27)
    fitted = fit_candidate(pipeline, train, labels, "regression", folds, "root_mean_squared_error", {})
    assert RecordedPreprocessing.fit_samples == [rows.tolist() for rows, _ in folds] + [list(range(12))]
    assert fitted.training_metrics is None
    assert fitted.scores["root_mean_squared_error"].validation_mean == pytest.approx(0, abs=1e-10)
    assert len(fitted.scores["root_mean_squared_error"].train_folds) == 3
    metrics, _ = evaluate_candidate(fitted.pipeline, full.iloc[12:], target.iloc[12:], "regression", None)
    assert metrics["root_mean_squared_error"] == pytest.approx(0, abs=1e-10)
    assert len(RecordedPreprocessing.fit_samples) == 4
    assert not hasattr(pipeline.named_steps["model"], "coef_")


def test_req015_partial_grid_chooses_finite_lowest_error_and_preserves_fixed_parameters() -> None:
    """Rank valid models by positive RMSE and keep failed combinations inspectable."""
    frame = pd.DataFrame({"x": np.arange(18)})
    labels = pd.Series(np.arange(18, dtype=float))
    folds = make_cv_splits(labels, "regression", 3, True, 45)
    pipeline = Pipeline([("preprocessing", FunctionTransformer()), ("model", KNeighborsRegressor(weights="distance"))])
    fitted = fit_candidate(
        pipeline, frame, labels, "regression", folds, "root_mean_squared_error",
        {"n_neighbors": [1, 3, 100], "p": [1, 2]},
    )
    assert len(fitted.combinations) == 6
    valid = [item for item in fitted.combinations if not item.failed]
    invalid = [item for item in fitted.combinations if item.failed]
    assert len(valid) == 4 and len(invalid) == 2
    assert all(item.rank is None for item in invalid)
    errors = [item.scores["root_mean_squared_error"].validation_mean for item in valid]
    assert all(score is not None and score >= 0 for score in errors)
    assert fitted.scores["root_mean_squared_error"].validation_mean == min(score for score in errors if score is not None)
    assert fitted.pipeline.named_steps["model"].weights == "distance"
    assert fitted.pipeline.named_steps["model"].n_neighbors == fitted.best_parameters["n_neighbors"]
    with pytest.raises(CandidateFailure):
        fit_candidate(pipeline, frame, labels, "regression", folds, "root_mean_squared_error", {"n_neighbors": [100]})


def test_req015_grid_refits_only_best_and_classification_maximizes_f1() -> None:
    """Compare fitted candidates on training folds and refit exactly one best estimator."""
    RecordedPreprocessing.fit_samples.clear()
    labels = pd.Series([0] * 12 + [1] * 12)
    frame = pd.DataFrame({"feature": np.arange(24)})
    folds = make_cv_splits(labels, "classification", 3, True, 11)
    fitted = fit_candidate(
        Pipeline([("preprocessing", RecordedPreprocessing()), ("model", DecisionTreeClassifier(random_state=7))]),
        frame, labels, "classification", folds, "f1score", {"max_depth": [1, 2, None]},
    )
    assert len(RecordedPreprocessing.fit_samples) == 3 * 3 + 1
    assert RecordedPreprocessing.fit_samples[-1] == list(range(24))
    scores = [item.scores["f1score"].validation_mean for item in fitted.combinations]
    assert fitted.scores["f1score"].validation_mean == max(score for score in scores if score is not None)


def test_req015_grid_reports_combinations_when_every_fit_fails() -> None:
    """Keep the attempted grid when sklearn cannot produce any fitted fold."""
    frame = pd.DataFrame({"x": range(16)})
    labels = pd.Series([0, 1] * 8)
    folds = make_cv_splits(labels, "classification", 4, True, 42)
    pipeline = Pipeline([("preprocessing", FunctionTransformer()), ("model", DecisionTreeClassifier())])
    with pytest.raises(SearchFailure) as failure:
        fit_candidate(pipeline, frame, labels, "classification", folds, None, {"max_depth": [0, -1]})
    assert [row.parameters for row in failure.value.combinations] == [{"max_depth": 0}, {"max_depth": -1}]
    assert all(row.failed and row.rank is None for row in failure.value.combinations)


def test_req021_holdout_mode_only_scores_passed_training_partition() -> None:
    """A holdout-only fit returns training scores without requiring test data."""
    frame = pd.DataFrame({"x": [1, 2, 3, 4]})
    labels = pd.Series([4, 7, 10, 13])
    pipeline = Pipeline([("preprocessing", FunctionTransformer()), ("model", LinearRegression())])
    result = fit_candidate(pipeline, frame, labels, "regression", None, None, {})
    assert result.training_metrics is not None
    assert result.training_metrics["mean_absolute_error"] == pytest.approx(0)
    assert result.scores == {}
    assert not result.combinations


def test_req014_unavailable_r_squared_stays_explicit() -> None:
    """Keep fold-level R-squared unavailable for singleton validation sets."""
    frame = pd.DataFrame({"x": [0, 1, 2, 3]})
    labels = pd.Series([1., 3., 5., 7.])
    pipeline = Pipeline([("preprocessing", FunctionTransformer()), ("model", LinearRegression())])
    folds = make_cv_splits(labels, "regression", 4, False, 42)
    result = fit_candidate(pipeline, frame, labels, "regression", folds, None, {})
    assert result.scores["r2_score"].validation_folds == (None,) * 4
    assert result.scores["r2_score"].validation_mean is None
    assert result.scores["r2_score"].validation_std is None
    assert result.scores["mean_absolute_error"].validation_mean == pytest.approx(0, abs=1e-10)


@pytest.mark.parametrize(("encoder", "sparse"), [("OneHotEncoder", True), ("OrdinalEncoder", False)])
def test_req014_cv_fits_combined_numeric_and_categorical_preprocessing(
    encoder: Literal["OneHotEncoder", "OrdinalEncoder"], sparse: bool,
) -> None:
    """Retain the training feature representation with no learned holdout categories."""
    frame = pd.DataFrame({
        "x": [*range(24)],
        "colour": [f"colour{i % 12}" for i in range(24)],
    })
    labels = pd.Series([0, 1] * 12)
    pipeline = build_candidate_pipeline(
        ModelConfig(DecisionTreeClassifier(random_state=7)),
        PreprocessingConfig(
            name="prepared", numerical_scaler="StandardScaler", missing_numerical_values="median",
            missing_categorical_values="constant", categorical_encoding=encoder,
        ),
        {"numerical": ["x"], "categorical": ["colour"]},
    )
    folds = make_cv_splits(labels, "classification", 3, True, 45)
    result = fit_candidate(pipeline, frame, labels, "classification", folds, None, {"max_depth": [1, 3]})
    heldout = pd.DataFrame({"x": [np.nan, 2000.], "colour": ["holdout only", pd.NA]})
    transformer = result.pipeline.named_steps["preprocessing"]
    assert transformer.sparse_output_ == sparse
    assert transformer.named_transformers_["numerical"].named_steps["scaler"].mean_[0] == pytest.approx(11.5)
    assert "holdout only" not in transformer.named_transformers_["categorical"].named_steps["encoder"].categories_[0]
    metrics, _ = evaluate_candidate(result.pipeline, heldout, pd.Series([0, 1]), "classification", None)
    assert metrics["accuracy"] is not None
