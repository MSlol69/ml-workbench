"""Verify the F-006 configuration catalog and read-only validation contract."""

from uuid import UUID, uuid4

import pandas as pd
import pytest
from fastapi.testclient import TestClient

from backend.app.api import datasets as dataset_api
from backend.app.api import experiments as experiment_api
from backend.app.core.dataset_store import DatasetStore, StoredDataset
from backend.app.main import app
from backend.app.schemas.experiment_configuration import ConfigurationValidation, ExperimentConfiguration
from backend.app.services.configuration_validation import validate_configuration
from backend.ml_engine.experiments.experiment_runner import ExperimentRunner


@pytest.fixture
def client(monkeypatch: pytest.MonkeyPatch) -> TestClient:
    """Provide an isolated version of the process-local dataset API."""
    monkeypatch.setattr(dataset_api, "store", DatasetStore())
    return TestClient(app)


def upload(client: TestClient, contents: str = "feature,target\n1,0\n2,1\n3,0\n4,1\n") -> str:
    """Upload a small CSV using the public API and return its reference."""
    response = client.post("/api/datasets", files={"file": ("sample.csv", contents.encode())})
    assert response.status_code == 201
    dataset_id: str = response.json()["dataset_id"]
    return dataset_id


def draft(dataset_id: str | None, target: str | None = "target") -> dict[str, object]:
    """Build the smallest modeled classification draft used by these scenarios."""
    return {
        "dataset_id": dataset_id, "target": target, "task": "classification",
        "preprocessing": [],
        "models": [{"id": "tree", "name": "Tree", "model_id": "DecisionTreeClassifier", "parameters": {}}],
    }


@pytest.mark.parametrize(
    ("task", "model_ids"),
    [
        ("classification", {
            "LogisticRegression", "KNeighborsClassifier", "DecisionTreeClassifier",
            "RandomForestClassifier", "SVC",
        }),
        ("regression", {
            "LinearRegression", "KNeighborsRegressor", "DecisionTreeRegressor",
            "RandomForestRegressor", "SVR",
        }),
    ],
)
def test_req004_005_catalog_matches_trusted_estimator_factory(
    client: TestClient, task: str, model_ids: set[str]
) -> None:
    """Check all public IDs and that the advertised defaults construct fresh estimators."""
    response = client.get("/api/options")
    assert response.status_code == 200
    payload = response.json()
    assert payload["limits"] == {
        "models": 8, "preprocessing": 8, "cv_folds": 20, "search_values": 30,
        "grid_combinations": 500, "planned_fits": 20_000,
    }
    definitions = [model for model in payload["models"] if model["task"] == task]
    assert {model["id"] for model in definitions} == model_ids
    assert len(definitions) == len(model_ids)

    from backend.app.services.configuration_catalog import create_estimator

    for model in definitions:
        assert model["description"]
        estimator = create_estimator(model["id"], {})
        assert type(estimator).__name__ == model["id"]
        assert create_estimator(model["id"], {}) is not estimator
        expected = {parameter["id"]: parameter["default"] for parameter in model["parameters"]}
        actual = estimator.get_params()
        assert {key: actual[key] for key in expected} == expected


def test_req004_catalog_options_are_all_accepted(client: TestClient) -> None:
    """Validate all documented preprocessing options through the public endpoint."""
    catalog = client.get("/api/options")
    assert catalog.status_code == 200
    expected = {
        "numerical_scaler": {None, "StandardScaler", "MinMaxScaler", "RobustScaler"},
        "missing_numerical_values": {None, "mean", "median", "most_frequent"},
        "missing_categorical_values": {None, "constant", "most_frequent"},
        "categorical_encoding": {None, "OneHotEncoder", "OrdinalEncoder"},
    }
    categories = catalog.json()["preprocessing"]
    assert {category["id"] for category in categories} == expected.keys()
    request = draft(upload(client))
    for category in categories:
        field = category["id"]
        assert {option["value"] for option in category["options"]} == expected[field]
        for option in category["options"]:
            assert option["description"]
            request["preprocessing"] = [{"id": "prep", "name": "Option", field: option["value"]}]
            result = client.post("/api/experiments/validate", json=request)
            assert result.status_code == 200
            assert result.json()["ready"]


@pytest.mark.parametrize(
    ("model_id", "parameter", "value", "code"),
    [
        ("os.system", "file", "forbidden", "unknown_model"),
        ("DecisionTreeClassifier", "max_depth", False, "invalid_parameter"),
        ("DecisionTreeClassifier", "max_depth", "5", "invalid_parameter"),
        ("DecisionTreeClassifier", "max_depth", -1, "invalid_parameter"),
        ("DecisionTreeClassifier", "min_samples_split", 1, "invalid_parameter"),
        ("RandomForestClassifier", "n_estimators", 201, "invalid_parameter"),
        ("RandomForestClassifier", "n_jobs", -1, "unknown_parameter"),
        ("RandomForestClassifier", "random_state", 2**32, "invalid_parameter"),
        ("LogisticRegression", "C", 0, "invalid_parameter"),
        ("LogisticRegression", "C", None, "invalid_parameter"),
        ("LogisticRegression", "max_iter", 1.5, "invalid_parameter"),
        ("SVC", "kernel", "precomputed", "invalid_parameter"),
        ("SVC", "gamma", 0.1, "invalid_parameter"),
        ("LinearRegression", "fit_intercept", True, "model_task_mismatch"),
    ],
)
def test_req005_model_parameters_reject_untrusted_values(
    client: TestClient, model_id: str, parameter: str, value: object, code: str
) -> None:
    """Return candidate-scoped issues for unapproved models, tasks or parameter values."""
    request = draft(upload(client))
    request["models"] = [{
        "id": "candidate", "name": "Candidate", "model_id": model_id,
        "parameters": {parameter: value},
    }]
    response = client.post("/api/experiments/validate", json=request)
    assert response.status_code == 200
    assert response.json()["ready"] is False
    issue, = response.json()["issues"]
    assert issue["code"] == code
    assert issue["section"] == "models"
    assert issue["severity"] == "error"
    assert issue["candidate_id"] == "candidate"
    assert issue["field"] == ("model_id" if code in {"unknown_model", "model_task_mismatch"} else parameter)
    assert issue["message"]


def test_req005_accepts_custom_parameter_types_and_bounds(client: TestClient) -> None:
    """Apply validated overrides, including null depth and an inclusive integer seed."""
    from backend.app.services.configuration_catalog import create_estimator

    tree = create_estimator("DecisionTreeClassifier", {"max_depth": None, "random_state": 2**32 - 1})
    assert tree.get_params()["max_depth"] is None
    assert tree.get_params()["random_state"] == 2**32 - 1
    assert create_estimator("LinearRegression", {"fit_intercept": False}).get_params()["fit_intercept"] is False
    assert create_estimator("LogisticRegression", {"C": 1.25}).get_params()["C"] == pytest.approx(1.25)
    assert create_estimator("SVC", {"kernel": "poly", "gamma": "auto"}).get_params()["kernel"] == "poly"
    assert client.post("/api/experiments/validate", json=draft(upload(client))).json()["ready"]


@pytest.mark.parametrize(
    ("contents", "task", "expected_code"),
    [
        ("feature,target\n" + "1,cat\n2,dog\n" * 5 + "3,\n", "classification", "target_missing_values"),
        ("feature,target\n1,1.25\n2,2.5\n", "classification", "classification_target_type"),
        ("feature,target\n1,inf\n2,2\n", "regression", "target_nonfinite"),
        ("feature,target\n1,cat\n2,dog\n", "regression", "regression_target_type"),
        ("feature,target\n1,cat\n2,cat\n", "classification", "classification_class_count"),
        ("feature,target\n1,0\n2,0\n3,1\n", "classification", "classification_class_size"),
        ("target\ncat\ndog\n", "classification", "no_features"),
        ("feature,target\n,1\n,0\n,1\n,0\n", "classification", "no_feature_values"),
    ],
)
def test_req002_003_checks_the_complete_parsed_target(
    client: TestClient, contents: str, task: str, expected_code: str
) -> None:
    """Apply engine target checks even to values outside the preview."""
    request = draft(upload(client, contents))
    request["task"] = task
    response = client.post("/api/experiments/validate", json=request)
    assert response.status_code == 200
    assert response.json()["ready"] is False
    assert any(
        issue["code"] == expected_code and issue["section"] == "data"
        for issue in response.json()["issues"]
    )


@pytest.mark.parametrize("dtype", ["datetime", "timedelta"])
def test_req004_unsupported_dtype_is_an_actionable_error(client: TestClient, dtype: str) -> None:
    """Reject explicit unsupported engine dtypes without coercing source data."""
    dataset_id = upload(client)
    entry = dataset_api.store.get(UUID(dataset_id))
    assert entry is not None
    replacement = pd.date_range("2020-01-01", periods=4) if dtype == "datetime" else pd.to_timedelta(range(4), unit="D")
    entry.dataset.data["feature"] = replacement
    outcome = client.post("/api/experiments/validate", json=draft(dataset_id)).json()
    issue, = outcome["issues"]
    assert outcome["ready"] is False
    assert issue["code"] == "unsupported_features"
    assert dtype in issue["message"] and "feature" in issue["message"]


def test_req017_dataset_default_target_patch_lifecycle(client: TestClient) -> None:
    """Round-trip the exact source header name without changing data or accounting."""
    label = " Event (y) "
    dataset_id = upload(client, f"feature,{label}\n1,cat\n2,dog\n")
    path = f"/api/datasets/{dataset_id}"
    before = client.get(path).json()
    assert before["default_target"] is None
    storage = client.get("/api/datasets").json()["storage"]
    response = client.patch(f"{path}/target", json={"target": label})
    assert response.status_code == 200
    assert "preview" not in response.json()
    assert response.json()["default_target"] == label
    assert client.patch(f"{path}/target", json={"target": label.strip()}).status_code == 422
    assert client.patch(f"{path}/target", json={}).status_code == 422
    assert client.patch(f"{path}/target", json={"target": True}).status_code == 422
    assert client.get(path).json() == {**before, "default_target": label}
    inventory = client.get("/api/datasets").json()
    assert inventory["storage"] == storage
    assert inventory["datasets"][0]["default_target"] == label
    assert client.patch(f"{path}/target", json={"target": None}).json()["default_target"] is None
    assert client.get(path).json() == before
    assert client.delete(path).status_code == 204
    assert client.patch(f"{path}/target", json={"target": label}).status_code == 404


def test_req002_explicit_targets_override_default_without_fitting_or_mutating(
    client: TestClient, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Validate two targets and tasks on one resident frame without invoking the runner."""
    dataset_id = upload(client, "feature,target,score\n1,cat,2.5\n2,dog,3.5\n3,cat,4\n4,dog,6\n")
    endpoint = f"/api/datasets/{dataset_id}/target"
    assert client.patch(endpoint, json={"target": "score"}).status_code == 200
    entry = dataset_api.store.get(UUID(dataset_id))
    assert entry is not None
    before = entry.dataset.data.copy()

    def forbid_training(*args: object, **kwargs: object) -> None:
        """Fail if either an estimator fit or the experiment runner is called."""
        pytest.fail("Validation attempted to train a model.")

    from sklearn.linear_model import LinearRegression
    from sklearn.pipeline import Pipeline
    from sklearn.tree import DecisionTreeClassifier

    monkeypatch.setattr(ExperimentRunner, "run_experiment", forbid_training)
    monkeypatch.setattr(LinearRegression, "fit", forbid_training)
    monkeypatch.setattr(DecisionTreeClassifier, "fit", forbid_training)
    monkeypatch.setattr(Pipeline, "fit", forbid_training)
    validate = "/api/experiments/validate"
    assert client.post(validate, json=draft(dataset_id)).json()["ready"]
    regression = draft(dataset_id, "score")
    regression["task"] = "regression"
    regression["models"] = [{
        "id": "linear", "name": "Linear", "model_id": "LinearRegression",
        "parameters": {"fit_intercept": False},
    }]
    assert client.post(validate, json=regression).json()["ready"]
    empty = client.post(validate, json=draft(dataset_id, None)).json()
    assert empty["ready"] is False
    assert empty["issues"][0]["code"] == "target_required"
    assert entry.dataset.y_label == "score"
    pd.testing.assert_frame_equal(entry.dataset.data, before)


def test_req006_reports_structured_errors_and_nonblocking_warnings(client: TestClient) -> None:
    """Associate errors and warnings with actionable fields and candidate identifiers."""
    request = draft(upload(client))
    request["preprocessing"] = [{"id": "encode", "name": "Encoding", "categorical_encoding": "OneHotEncoder"}]
    response = client.post("/api/experiments/validate", json=request)
    assert response.status_code == 200
    result = response.json()
    assert result["ready"] is True
    warning, = result["issues"]
    assert warning["severity"] == "warning" and warning["candidate_id"] == "encode"
    assert warning["section"] == "preprocessing" and warning["field"] == "categorical_encoding"
    request["preprocessing"] = [{"id": "encode", "name": "Encoding", "categorical_encoding": "unknown"}]
    issue, = client.post("/api/experiments/validate", json=request).json()["issues"]
    assert issue["code"] == "unknown_preprocessing_option" and issue["severity"] == "error"


def test_req004_005_reports_candidate_compatibility_without_training(client: TestClient) -> None:
    """Keep missing values and raw categories advisory, but reject known KNN failure."""
    dataset_id = upload(client, "feature,city,target\n1,a,0\n,b,1\n3,,0\n4,b,1\n")
    request = draft(dataset_id)
    outcome = client.post("/api/experiments/validate", json=request).json()
    assert outcome["ready"] is True
    assert {(issue["code"], issue["field"]) for issue in outcome["issues"]} == {
        ("raw_categorical_features", "categorical_encoding"),
        ("unhandled_missing_features", "missing_numerical_values"),
        ("unhandled_missing_features", "missing_categorical_values"),
    }

    request["models"] = [{"id": "knn", "name": "KNN", "model_id": "KNeighborsClassifier"}]
    outcome = client.post("/api/experiments/validate", json=request).json()
    assert outcome["ready"] is False
    assert any(
        issue["code"] == "neighbors_exceed_training_rows" and issue["candidate_id"] == "knn"
        for issue in outcome["issues"]
    )


def test_req017_dataset_removed_during_validation_is_unavailable(
    client: TestClient, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Reject readiness if the captured frame is removed before the response is sent."""
    dataset_id = upload(client)
    def remove_after_checks(
        config: ExperimentConfiguration, entry: StoredDataset | None,
    ) -> ConfigurationValidation:
        """Simulate a deletion finishing while the worker still holds the frame."""
        outcome = validate_configuration(config, entry)
        if entry is not None:
            assert dataset_api.store.delete(entry.dataset_id)
            assert outcome.ready
        return outcome

    monkeypatch.setattr(experiment_api, "validate_configuration", remove_after_checks)
    response = client.post("/api/experiments/validate", json=draft(dataset_id))
    assert response.status_code == 200 and response.json()["ready"] is False
    assert response.json()["issues"][0]["code"] == "dataset_unavailable"


def test_req006_rejects_a_dataset_with_no_possible_holdout(client: TestClient) -> None:
    """Block a one-row regression draft regardless of future split settings."""
    request = draft(upload(client, "feature,target\n1,2.5\n"))
    request["task"] = "regression"
    request["models"] = [{"id": "linear", "name": "Linear", "model_id": "LinearRegression"}]
    outcome = client.post("/api/experiments/validate", json=request).json()
    assert outcome["ready"] is False
    issue, = outcome["issues"]
    assert issue["code"] == "insufficient_rows" and issue["field"] == "dataset_id"


def test_req006_reports_missing_datasets_selections_and_models(client: TestClient) -> None:
    """Report absent references with structured issues instead of silently resuming."""
    unavailable = client.post("/api/experiments/validate", json=draft(str(uuid4()))).json()
    assert unavailable["ready"] is False
    assert unavailable["issues"][0]["code"] == "dataset_unavailable"
    request = draft(None, None)
    request.update(task=None, models=[])
    missing = client.post("/api/experiments/validate", json=request).json()
    assert missing["ready"] is False
    assert {issue["code"] for issue in missing["issues"]} == {
        "dataset_required", "target_required", "task_required", "model_required",
    }
    request = draft(upload(client), "unavailable")
    issue, = client.post("/api/experiments/validate", json=request).json()["issues"]
    assert issue["code"] == "target_unavailable" and issue["field"] == "target"


@pytest.mark.parametrize("section", ["preprocessing", "models"])
def test_req006_bounds_candidates_and_rejects_duplicate_ids(client: TestClient, section: str) -> None:
    """Reject oversized requests and preserve unique per-section issue identities."""
    request = draft(upload(client))
    candidate = {"id": "same", "name": "Candidate", "model_id": "DecisionTreeClassifier"} if section == "models" else {
        "id": "same", "name": "Candidate",
    }
    request[section] = [candidate] * 9
    assert client.post("/api/experiments/validate", json=request).status_code == 422
    request[section] = [candidate] * 2
    duplicate = client.post("/api/experiments/validate", json=request).json()
    assert duplicate["ready"] is False
    assert any(issue["code"] == "duplicate_candidate_id" for issue in duplicate["issues"])


def test_req005_rejects_casefolded_model_names(client: TestClient) -> None:
    """F-039: compare trimmed names case-insensitively in preflight and execution."""
    from uuid import uuid4

    request = draft(upload(client))
    request["models"] = [
        {"id": "first", "name": " Straße ", "model_id": "DecisionTreeClassifier"},
        {"id": "second", "name": "STRASSE", "model_id": "DecisionTreeClassifier"},
    ]
    preflight = client.post("/api/experiments/validate", json=request).json()
    assert preflight["ready"] is False
    assert any(
        (issue["code"], issue["candidate_id"], issue["field"]) == ("duplicate_candidate_name", "second", "name")
        for issue in preflight["issues"]
    )
    run = client.post(f"/api/experiments/{uuid4()}/executions", json={
        "execution_id": str(uuid4()), "name": "Run", "configuration": request,
    })
    assert run.status_code == 422
    assert any(issue["code"] == "duplicate_candidate_name" for issue in run.json()["detail"]["issues"])


def test_req005_bounds_parameter_count_and_forbids_executable_shapes(client: TestClient) -> None:
    """Permit only bounded maps of scalar parameter values at the request boundary."""
    request = draft(upload(client))
    candidate = {"id": "tree", "name": "Tree", "model_id": "DecisionTreeClassifier"}
    request["models"] = [{**candidate, "parameters": {f"p{i}": i for i in range(17)}}]
    assert client.post("/api/experiments/validate", json=request).status_code == 422
    request["models"] = [{**candidate, "parameters": {"max_depth": {"import": "os"}}}]
    assert client.post("/api/experiments/validate", json=request).status_code == 422


def test_req005_nonfinite_parameter_is_rejected_with_json_safe_feedback(client: TestClient) -> None:
    """Handle a JSON number that overflows float without returning that value."""
    dataset_id = upload(client)
    response = client.post(
        "/api/experiments/validate",
        headers={"content-type": "application/json"},
        content=(
            '{"dataset_id": "' + dataset_id + '", "target": "target", "task": "classification", '
            '"models": [{"id": "model", "name": "Model", "model_id": "LogisticRegression", '
            '"parameters": {"C": 1e309}}]}'
        ),
    )
    assert response.status_code == 200
    assert response.json()["issues"][0]["code"] == "invalid_parameter"
    assert "finite" in response.json()["issues"][0]["message"]


@pytest.mark.parametrize("operation", ["validation", "default_target"])
def test_req005_malformed_nonfinite_json_returns_safe_schema_errors(
    client: TestClient, operation: str,
) -> None:
    """Omit untrusted input from new routes' malformed-shape responses."""
    path = "/api/experiments/validate" if operation == "validation" else f"/api/datasets/{uuid4()}/target"
    method = "POST" if operation == "validation" else "PATCH"
    response = client.request(
        method, path, headers={"content-type": "application/json"}, content='{"target": 1e309}',
    )
    assert response.status_code == 422
    issue, = response.json()["detail"]
    assert issue["loc"] == ["body", "target"]
    assert issue["msg"] and issue["type"]
    assert "input" not in issue
