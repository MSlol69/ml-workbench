import pandas as pd
import pytest

from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

from backend.ml_engine.evaluation.comparison import (
    create_comparison_dataframe,
    sort_comparison_dataframe,
)
from backend.ml_engine.experiments.experiment_result import ExperimentResult


# --------------------------------------------------
# Fixtures and helpers
# --------------------------------------------------

def make_result(model_name, preprocessing_name, metrics):
    """Create an ExperimentResult without training a model."""
    return ExperimentResult(
        model_name=model_name,
        preprocessing_name=preprocessing_name,
        pipeline=Pipeline([("scaler", StandardScaler())]),
        metrics=metrics,
    )


@pytest.fixture
def classification_results():
    return [
        make_result(
            "LogisticRegression",
            "standard",
            {
                "accuracy": 0.79,
                "precision": 0.90,
                "recall": 0.71,
                "f1score": 0.78,
            },
        ),
        make_result(
            "SVM",
            "minmax",
            {
                "accuracy": 0.94,
                "precision": 0.84,
                "recall": 0.91,
                "f1score": 0.87,
            },
        ),
        make_result(
            "KNN",
            "standard",
            {
                "accuracy": 0.86,
                "precision": 0.86,
                "recall": 0.84,
                "f1score": 0.85,
            },
        ),
    ]


@pytest.fixture
def regression_results():
    return [
        make_result(
            "LinearRegression",
            "standard",
            {
                "mean_absolute_error": 2.0,
                "root_mean_squared_error": 2.4,
                "r2_score": 0.61,
            },
        ),
        make_result(
            "Ridge",
            "minmax",
            {
                "mean_absolute_error": 1.6,
                "root_mean_squared_error": 3.0,
                "r2_score": 0.82,
            },
        ),
        make_result(
            "RandomForestRegressor",
            "standard",
            {
                "mean_absolute_error": 1.8,
                "root_mean_squared_error": 2.1,
                "r2_score": 0.74,
            },
        ),
    ]


@pytest.fixture
def classification_df(classification_results):
    return create_comparison_dataframe(classification_results)


@pytest.fixture
def regression_df(regression_results):
    return create_comparison_dataframe(regression_results)


# --------------------------------------------------
# DataFrame creation
# --------------------------------------------------

def test_create_classification_dataframe(classification_df):
    expected_columns = [
        "result_id",
        "model_name",
        "preprocessing_name",
        "accuracy",
        "precision",
        "recall",
        "f1score",
    ]

    assert isinstance(classification_df, pd.DataFrame)
    assert classification_df.shape == (3, 7)
    assert classification_df.columns.tolist() == expected_columns

    assert classification_df["result_id"].tolist() == [0, 1, 2]
    assert classification_df["model_name"].tolist() == [
        "LogisticRegression",
        "SVM",
        "KNN",
    ]
    assert classification_df["preprocessing_name"].tolist() == [
        "standard",
        "minmax",
        "standard",
    ]


def test_create_regression_dataframe(regression_df):
    expected_columns = [
        "result_id",
        "model_name",
        "preprocessing_name",
        "mean_absolute_error",
        "root_mean_squared_error",
        "r2_score",
    ]

    assert isinstance(regression_df, pd.DataFrame)
    assert regression_df.shape == (3, 6)
    assert regression_df.columns.tolist() == expected_columns


def test_dataframe_preserves_metric_values(
    classification_results, classification_df
):
    for i, result in enumerate(classification_results):
        row = classification_df.iloc[i]

        assert row["result_id"] == i
        assert row["model_name"] == result.model_name
        assert row["preprocessing_name"] == result.preprocessing_name

        for metric, value in result.metrics.items():
            assert row[metric] == pytest.approx(value)


def test_dataframe_initially_preserves_result_order(
    classification_df,
):
    # The function must not automatically rank the results.
    assert classification_df["result_id"].tolist() == [0, 1, 2]

    # The highest-accuracy model is not originally first.
    assert classification_df.iloc[0]["accuracy"] == 0.79
    assert classification_df.iloc[1]["accuracy"] == 0.94


@pytest.mark.parametrize("invalid_results", [None, []])
def test_create_dataframe_rejects_empty_results(invalid_results):
    with pytest.raises(ValueError, match="No results"):
        create_comparison_dataframe(invalid_results)


def test_create_dataframe_with_single_result(classification_results):
    df = create_comparison_dataframe([classification_results[0]])

    assert len(df) == 1
    assert df.iloc[0]["result_id"] == 0
    assert df.iloc[0]["model_name"] == "LogisticRegression"
    assert df.iloc[0]["accuracy"] == pytest.approx(0.79)


def test_duplicate_model_names_have_unique_ids():
    results = [
        make_result("SVM", "standard", {"accuracy": 0.8}),
        make_result("SVM", "standard", {"accuracy": 0.9}),
    ]

    df = create_comparison_dataframe(results)

    assert len(df) == 2
    assert df["result_id"].tolist() == [0, 1]
    assert df["model_name"].tolist() == ["SVM", "SVM"]


def test_creation_does_not_modify_results(classification_results):
    original_metrics = [
        result.metrics.copy() for result in classification_results
    ]
    original_order = list(classification_results)

    create_comparison_dataframe(classification_results)

    assert all(
        result is original
        for result, original in zip(classification_results, original_order)
    )
    assert [
        result.metrics for result in classification_results
    ] == original_metrics


# --------------------------------------------------
# Sorting: Higher is better
# --------------------------------------------------

@pytest.mark.parametrize(
    "sort_by, expected_order",
    [
        ("accuracy", [1, 2, 0]),
        ("precision", [0, 2, 1]),
        ("recall", [1, 2, 0]),
        ("f1score", [1, 2, 0]),
    ],
)
def test_classification_sort_descending(
    classification_df, sort_by, expected_order
):
    sorted_df = sort_comparison_dataframe(classification_df, sort_by)

    assert sorted_df["result_id"].tolist() == expected_order
    assert sorted_df[sort_by].is_monotonic_decreasing


def test_r2_score_sort_descending(regression_df):
    sorted_df = sort_comparison_dataframe(
        regression_df, sort_by="r2_score"
    )

    assert sorted_df["result_id"].tolist() == [1, 2, 0]
    assert sorted_df["r2_score"].is_monotonic_decreasing


# --------------------------------------------------
# Sorting: Lower is better
# --------------------------------------------------

@pytest.mark.parametrize(
    "sort_by, expected_order",
    [
        ("mean_absolute_error", [1, 2, 0]),
        ("root_mean_squared_error", [2, 0, 1]),
    ],
)
def test_regression_sort_ascending(
    regression_df, sort_by, expected_order
):
    sorted_df = sort_comparison_dataframe(regression_df, sort_by)

    assert sorted_df["result_id"].tolist() == expected_order
    assert sorted_df[sort_by].is_monotonic_increasing


# --------------------------------------------------
# Sorting validation
# --------------------------------------------------

@pytest.mark.parametrize(
    "invalid_df",
    [None, "not a dataframe", 42, [], {}],
)
def test_sort_rejects_invalid_dataframe(invalid_df):
    with pytest.raises(TypeError, match="df must be a dataframe"):
        sort_comparison_dataframe(invalid_df, "accuracy")


@pytest.mark.parametrize(
    "invalid_metric",
    [
        "unknown_metric",
        "r2_score",
        "mean_absolute_error",
        "",
    ],
)
def test_sort_rejects_missing_columns(
    classification_df, invalid_metric
):
    with pytest.raises(ValueError, match="sort_by not in columns"):
        sort_comparison_dataframe(classification_df, invalid_metric)


@pytest.mark.parametrize(
    "invalid_metric",
    [
        "result_id",
        "model_name",
        "preprocessing_name",
    ],
)
def test_sort_rejects_non_metric_columns(
    classification_df, invalid_metric
):
    with pytest.raises(
        ValueError,
        match="sort_by not a valid sorting direction",
    ):
        sort_comparison_dataframe(classification_df, invalid_metric)


# --------------------------------------------------
# Immutability and repeated sorting
# --------------------------------------------------

def test_sort_does_not_modify_original_dataframe(classification_df):
    original_df = classification_df.copy(deep=True)

    sorted_df = sort_comparison_dataframe(
        classification_df, "accuracy"
    )

    pd.testing.assert_frame_equal(classification_df, original_df)
    assert sorted_df is not classification_df


def test_sort_multiple_times_using_original_dataframe(
    classification_df,
):
    original_df = classification_df.copy(deep=True)

    by_accuracy = sort_comparison_dataframe(
        classification_df, "accuracy"
    )
    by_precision = sort_comparison_dataframe(
        classification_df, "precision"
    )

    assert by_accuracy["result_id"].tolist() == [1, 2, 0]
    assert by_precision["result_id"].tolist() == [0, 2, 1]

    # Both sorting operations must leave the input unchanged.
    pd.testing.assert_frame_equal(classification_df, original_df)


# --------------------------------------------------
# Result selection
# --------------------------------------------------

def test_result_ids_preserved_after_sorting(classification_df):
    sorted_df = sort_comparison_dataframe(
        classification_df, "accuracy"
    )

    assert sorted_df["result_id"].tolist() == [1, 2, 0]
    assert set(sorted_df["result_id"]) == {0, 1, 2}


def test_retrieve_original_pipeline_after_sorting(
    classification_results, classification_df
):
    sorted_df = sort_comparison_dataframe(
        classification_df, "accuracy"
    )

    selected_id = int(sorted_df.iloc[0]["result_id"])
    selected_result = classification_results[selected_id]

    assert selected_id == 1
    assert selected_result.model_name == "SVM"
    assert selected_result.pipeline is classification_results[1].pipeline


def test_each_result_can_be_selected(
    classification_results, classification_df
):
    sorted_df = sort_comparison_dataframe(
        classification_df, "f1score"
    )

    for _, row in sorted_df.iterrows():
        result_id = int(row["result_id"])
        original_result = classification_results[result_id]

        assert row["model_name"] == original_result.model_name
        assert row["preprocessing_name"] == original_result.preprocessing_name

        for metric, value in original_result.metrics.items():
            assert row[metric] == pytest.approx(value)
