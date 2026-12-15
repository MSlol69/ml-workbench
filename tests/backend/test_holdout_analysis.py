"""REQ-019 and REQ-020 acceptance checks for independent engine behavior."""
from io import StringIO

import pandas as pd
import pytest

from backend.ml_engine.datasets.analysis import correlation, statistics
from backend.ml_engine.datasets.dataset import Dataset
from backend.ml_engine.datasets.exploration import explore
from backend.ml_engine.datasets.validation import DatasetValidationError
from backend.ml_engine.experiments.holdout import holdout_rows


def test_feature_roles_leave_shared_data_intact() -> None:
    dataset = Dataset(StringIO("x,z,y\n1,2,3\n2,3,4"), "roles")
    dataset.data["z"] = pd.date_range("2020", periods=2)
    assert list(dataset.get_features_target("y")[0]) == ["x", "z"]
    assert list(dataset.get_features_target("y", ("z",))[0]) == ["x"]
    assert list(dataset.get_features_target("x", ("z",))[0]) == ["y"]
    for exclusions in [("y",), ("unknown",), ("x", "z")]:
        with pytest.raises(DatasetValidationError):
            dataset.get_features_target("y", exclusions)
    assert list(dataset.data) == ["x", "z", "y"]


def test_statistics_use_finite_values_and_sample_deviation() -> None:
    frame = pd.DataFrame({"n": [1., 2., 3., 4., float("inf"), None], "label": ["a", "a", "b", None, "b", "a"]})
    numerical, categorical = statistics(frame)
    assert numerical.missing == 1
    assert numerical.nonfinite == 1
    assert numerical.mean == 2.5
    assert numerical.std == pytest.approx(1.2909944487)
    assert (numerical.q1, numerical.q3) == (1.75, 3.25)
    assert (categorical.top, categorical.frequency, categorical.std) == ("a", 3, None)


def test_pairwise_correlation_and_undefined_values() -> None:
    x = pd.Series([1., 2., 3., 4., float("inf")])
    y = pd.Series([-1., -4., -9., -16., -25.])
    spearman, count = correlation(x, y, "spearman")
    assert spearman == pytest.approx(-1)
    assert count == 4
    assert correlation(x, y, "pearson")[0] != pytest.approx(-1)
    positive, count = correlation(x, x, "pearson")
    assert positive == pytest.approx(1)
    assert count == 4
    assert correlation(x, pd.Series([0.] * 5), "pearson") == (None, 4)
    assert correlation(x, pd.Series([None, 1., None, None, None]), "pearson") == (None, 1)


def test_training_scope_is_positional_and_deterministic() -> None:
    target = pd.Series(["a", "b"] * 10, index=[77] * 20)
    train, test = holdout_rows(target, "classification", .22, 42)
    assert (len(train), len(test)) == (15, 5)
    assert sorted(train + test) == list(range(20))
    assert set(target.iloc[test]) == {"a", "b"}
    assert (train, test) == holdout_rows(target, "classification", .22, 42)

def test_distributions_and_target_analysis_respect_data_types() -> None:
    """REQ-020: histograms count finite values, and nominal labels need explicit binary coding."""
    frame = pd.DataFrame({
        "number": [1., 2., 3., 4., 5., float("inf")],
        "binary": ["x", "x", "x", "y", "y", None],
        "class": ["east", "east", "west", "west", "north", "north"],
        "entirely_missing": [float("nan")] * 6,
        "datetime": pd.date_range("2020", periods=6),
    })
    histogram = explore(frame, "histogram", ["number"], "pearson", None, None, 2, 2)
    assert sum(item.count for item in histogram.frequencies) == 5
    categories = explore(frame, "categories", ["class"], "pearson", None, None, 2, 2)
    assert [item.count for item in categories.frequencies] == [2, 2, 2]
    distinct = explore(frame, "target_correlation", ["number"], "pearson", "class", "classification", 2, 2)
    assert not distinct.correlations
    assert distinct.message and "binary" in distinct.message
    binary = explore(frame, "target_correlation", ["number"], "pearson", "binary", "classification", 2, 2)
    assert binary.correlations[0].observations == 5
    assert binary.correlations[0].value == pytest.approx(.8660254038)
    assert binary.message and "x = 0, y = 1" in binary.message
    undefined = explore(frame, "box", ["entirely_missing"], "pearson", None, None, 2, 2)
    assert undefined.observations == 0 and not undefined.box
    assert statistics(frame)[-1].kind == "unsupported"
    box = explore(pd.DataFrame({"n": [0., 1., 2., 3., 4., 50.]}), "box", ["n"], "pearson", None, None, 2, 2)
    assert box.box == (0., 1.25, 2.5, 3.75, 4.)
    assert box.outliers == (50.,)
