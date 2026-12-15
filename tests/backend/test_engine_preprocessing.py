from io import StringIO
from typing import Literal

import numpy as np
import pandas as pd
import pytest
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.tree import DecisionTreeClassifier

from backend.ml_engine.datasets.dataset import Dataset
from backend.ml_engine.experiments.experiment import Experiment
from backend.ml_engine.experiments.experiment_runner import ExperimentRunner
from backend.ml_engine.models.model_config import ModelConfig
from backend.ml_engine.preprocessing.preprocessing_config import PreprocessingConfig


def make_dataset(frame: pd.DataFrame) -> Dataset:
    """Provide an engine dataset with dtypes that CSV cannot always preserve.

    Args:
        frame: Experiment data with a column named target.

    Returns:
        A dataset with the frame's dtypes and its target selected.
    """
    dataset = Dataset(StringIO(frame.to_csv(index=False)), "preprocessing fixture")
    dataset.data = frame
    dataset.set_y_label("target")
    return dataset


@pytest.mark.parametrize("imputer", ["constant", "most_frequent"])
@pytest.mark.parametrize("encoder", ["OneHotEncoder", "OrdinalEncoder"])
def test_req004_mixed_training_fits_imputation_scaling_and_encoding_on_train_only(
    imputer: Literal["constant", "most_frequent"],
    encoder: Literal["OneHotEncoder", "OrdinalEncoder"],
) -> None:
    """Train and predict with mixed dtypes, nullable booleans and unseen categories."""
    frame = pd.DataFrame({
        "nullable_flag": pd.Series([True, False] * 6, dtype="boolean"),
        "flag": [True, False] * 6,
        "csv_flag": pd.Series([True, False, None] * 4, dtype=object),
        "city": pd.Series(["known"] * 12, dtype="string"),
        "segment": pd.Categorical(["basic", "pro"] * 6),
        "numeric_category": pd.Categorical([2, 10, None] * 4),
        "age": pd.Series([0.0] * 12),
        "target": ["positive", "negative"] * 6,
    })
    dataset = make_dataset(frame)
    experiment = Experiment(
        dataset=dataset,
        test_size=0.25,
        random_state=7,
        models=[ModelConfig(DecisionTreeClassifier(random_state=7))],
        preprocessing_configs=[PreprocessingConfig(
            numerical_scaler="StandardScaler",
            missing_numerical_values="mean",
            missing_categorical_values=imputer,
            categorical_encoding=encoder,
        )],
    )
    train, test, _, _ = experiment.split_data()
    frame.loc[train.index, "age"] = [10.0, 20.0, 30.0, 10.0, np.nan, 30.0, 10.0, 20.0, 30.0]
    frame.loc[train.index[0], "nullable_flag"] = pd.NA
    frame.loc[test.index, "age"] = [100.0, 100.0, np.nan]
    frame.loc[test.index[0], "city"] = "held-out"
    frame.loc[test.index[0], "nullable_flag"] = pd.NA
    snapshot = frame.copy(deep=True)

    (result,) = ExperimentRunner(experiment).run_experiment()
    _, holdout, _, _ = experiment.split_data()
    # Most-frequent or constant imputation must also work during prediction.
    predictions = result.pipeline.predict(holdout)
    assert len(predictions) == 3
    assert set(predictions) <= {"positive", "negative"}
    preprocessing = result.pipeline[:-1]
    matrix = preprocessing.transform(holdout)
    names = list(preprocessing.get_feature_names_out())
    # Training mean is 20 and the post-imputation population variance is 600 / 9.
    expected_scaled = 80 / np.sqrt(600 / 9)
    np.testing.assert_allclose(
        matrix[:, names.index("numerical__age")],
        [expected_scaled, expected_scaled, 0],
        atol=1e-8,
    )
    if encoder == "OneHotEncoder":
        assert "categorical__city_held-out" not in names
        city = names.index("categorical__city_known")
        np.testing.assert_array_equal(matrix[:, city], [0, 1, 1])
        assert any(name.startswith("categorical__nullable_flag_") for name in names)
        assert any(name.startswith("categorical__flag_") for name in names)
        assert any(name.startswith("categorical__csv_flag_") for name in names)
        assert any(name.startswith("categorical__numeric_category_") for name in names)
    else:
        np.testing.assert_array_equal(matrix[:, names.index("categorical__city")], [-1, 0, 0])
        assert "categorical__nullable_flag" in names
        assert "categorical__flag" in names
        assert "categorical__csv_flag" in names
        assert "categorical__numeric_category" in names
    assert np.isfinite(matrix).all()
    pd.testing.assert_frame_equal(dataset.data, snapshot)


def test_req004_ordinal_encoding_preserves_missing_values_without_imputation() -> None:
    """Keep missing values missing when the user selects only ordinal encoding."""
    dataset = make_dataset(pd.DataFrame({
        "nullable_flag": pd.Series([True, False, pd.NA] * 4, dtype="boolean"),
        "target": [0, 1] * 6,
    }))
    experiment = Experiment(
        dataset=dataset,
        test_size=0.25,
        models=[ModelConfig(DecisionTreeClassifier(random_state=7))],
        preprocessing_configs=[PreprocessingConfig(categorical_encoding="OrdinalEncoder")],
    )

    (result,) = ExperimentRunner(experiment).run_experiment()
    probe = pd.DataFrame({"nullable_flag": pd.Series([False, True, pd.NA], dtype="boolean")})
    np.testing.assert_array_equal(result.pipeline[:-1].transform(probe), [[0], [1], [np.nan]])
    assert len(result.pipeline.predict(probe)) == 3


@pytest.mark.parametrize("numeric_strategy", ["mean", "median", "most_frequent"])
def test_req004_imputation_does_not_drop_entirely_missing_features(
    numeric_strategy: Literal["mean", "median", "most_frequent"],
) -> None:
    """Fit a real estimator and retain both numeric and categorical empty features."""
    dataset = make_dataset(pd.DataFrame({
        "signal": [0.0, 1.0] * 6,
        "empty_numeric": [np.nan] * 12,
        "empty_category": pd.Series([pd.NA] * 12, dtype="string"),
        "target": [0, 1] * 6,
    }))
    experiment = Experiment(
        dataset=dataset,
        test_size=0.25,
        models=[ModelConfig(DecisionTreeClassifier(random_state=7))],
        preprocessing_configs=[PreprocessingConfig(
            missing_numerical_values=numeric_strategy,
            missing_categorical_values="most_frequent",
            categorical_encoding="OneHotEncoder",
        )],
    )

    (result,) = ExperimentRunner(experiment).run_experiment()
    _, holdout, _, y_test = experiment.split_data()
    preprocessing = result.pipeline[:-1]
    assert list(preprocessing.get_feature_names_out()) == [
        "numerical__signal", "numerical__empty_numeric", "categorical__empty_category_0",
    ]
    np.testing.assert_array_equal(preprocessing.transform(holdout)[:, 1:], [[0, 1]] * 3)
    np.testing.assert_array_equal(result.pipeline.predict(holdout), y_test)


@pytest.mark.parametrize("configs", [None, [PreprocessingConfig(name="disabled")]])
def test_req004_req007_noop_preserves_raw_features_for_a_compatible_estimator(
    configs: list[PreprocessingConfig] | None,
) -> None:
    """Retain raw values, missing data, dtypes and order at the estimator boundary."""
    dataset = make_dataset(pd.DataFrame({
        "category": pd.Categorical(["a", "b", None] * 4),
        "target": [0, 1] * 6,
        "number": pd.Series([1, 2, pd.NA] * 4, dtype="Int64"),
        "flag": [True, False] * 6,
    }))
    snapshot = dataset.data.copy(deep=True)
    experiment = Experiment(
        dataset=dataset,
        test_size=0.25,
        models=[ModelConfig(HistGradientBoostingClassifier(
            categorical_features="from_dtype", max_iter=2, min_samples_leaf=2, random_state=7,
        ))],
        preprocessing_configs=configs,
    )

    (result,) = ExperimentRunner(experiment).run_experiment()
    _, holdout, _, _ = experiment.split_data()
    assert isinstance(holdout, pd.DataFrame)
    pd.testing.assert_frame_equal(result.pipeline[:-1].transform(holdout), holdout)
    assert list(result.pipeline.named_steps.model.feature_names_in_) == ["category", "number", "flag"]
    assert len(result.pipeline.predict(holdout)) == len(holdout)
    pd.testing.assert_frame_equal(dataset.data, snapshot)


def test_req004_req007_incompatible_raw_features_fail_without_hidden_encoding() -> None:
    """Isolate a raw-string fit failure from an explicitly encoded candidate."""
    dataset = make_dataset(pd.DataFrame({
        "text": ["a", "b"] * 6,
        "target": [0, 1] * 6,
    }))
    experiment = Experiment(
        dataset=dataset,
        test_size=0.25,
        models=[ModelConfig(DecisionTreeClassifier(random_state=7))],
        preprocessing_configs=[
            PreprocessingConfig(name="raw"),
            PreprocessingConfig(name="encoded", categorical_encoding="OrdinalEncoder"),
        ],
    )

    (result,) = ExperimentRunner(experiment).run_experiment()
    assert result.preprocessing_name == "encoded"
    experiment.preprocessing_configs = []
    with pytest.raises(RuntimeError, match="No successful combinations found"):
        ExperimentRunner(experiment).run_experiment()


@pytest.mark.parametrize(("column", "values", "dtype"), [
    ("start_date", pd.date_range("2026-01-01", periods=12), "datetime"),
    ("duration", pd.to_timedelta(range(12), unit="D"), "timedelta"),
    ("unknown_date", pd.DatetimeIndex([pd.NaT] * 12), "datetime"),
])
def test_req004_experiment_rejects_unsupported_temporal_features(
    column: str, values: pd.DatetimeIndex | pd.TimedeltaIndex, dtype: str,
) -> None:
    """Reject unsupported types for the whole run with a column-specific remedy."""
    dataset = make_dataset(pd.DataFrame({column: values, "target": [0, 1] * 6}))
    experiment = Experiment(
        dataset=dataset,
        test_size=0.25,
        models=[ModelConfig(DecisionTreeClassifier(random_state=7))],
    )

    with pytest.raises(ValueError, match="Not all columns can be resolved") as failure:
        ExperimentRunner(experiment).run_experiment()
    message = str(failure.value)
    assert column in message
    assert dtype in message
    assert "remove" in message.lower() or "convert" in message.lower()
