"""Exercise the distinct training and final-test stages and preflight fit budgets."""
from threading import Event
from uuid import uuid4

import pandas as pd
import pytest
from fastapi.testclient import TestClient
from sklearn.pipeline import Pipeline

from backend.app.core.execution_store import ExecutionStore
from backend.app.services import configuration_validation, experiment_execution
from backend.ml_engine.experiments.experiment_result import CandidateFailure
from tests.backend.test_execution_api import client, run_store, wait_for_run


def test_req021_retrain_then_test_latest_matching_configuration(
    client: TestClient, run_store: ExecutionStore,
) -> None:
    """Retire an earlier trained run and expose only explicitly tested results."""
    run_store.max_runs = run_store.max_results = 1
    csv = "x,y\n" + "".join(f"{i},{i * 3 + 1}\n" for i in range(20))
    dataset_id = client.post("/api/datasets", files={"file": ("sample.csv", csv)}).json()["dataset_id"]
    path = f"/api/experiments/{uuid4()}/executions"
    configuration = {
        "dataset_id": dataset_id, "target": "y", "task": "regression",
        "models": [{"id": "tree", "name": "Tree", "model_id": "DecisionTreeRegressor",
                    "parameters": {"max_depth": 10}, "search_space": {"max_depth": [2, 4]}}],
        "validation": {"strategy": "cv", "folds": 3},
    }
    identifiers = [str(uuid4()), str(uuid4())]
    digests = []
    for identifier in identifiers:
        assert client.post(path, json={
            "execution_id": identifier, "name": "Iterative", "configuration": configuration,
        }).status_code == 202
        detail = wait_for_run(client, identifier)
        assert detail["status"] == "trained"
        digest = client.get(f"/api/executions/{identifier}").json()["snapshot"]["partition_digest"]
        assert len(digest) == 64
        digests.append(digest)
    assert digests[0] == digests[1]

    obsolete, latest = (f"/api/executions/{identifier}" for identifier in identifiers)
    assert client.post(obsolete + "/test", json={"configuration": configuration}).status_code == 404
    assert client.get(obsolete).status_code == 404
    replay = client.post(path, json={
        "execution_id": identifiers[0], "name": "Iterative", "configuration": configuration,
    })
    assert replay.status_code == 409 and "superseded" in replay.json()["detail"]
    trained = client.get(latest).json()
    assert trained["results"] == []
    assert trained["snapshot"]["workload"]["total_fits"] == 7
    candidate, = trained["training_results"]
    assert candidate["folds"] == 3 and len(candidate["combinations"]) == 2
    assert all(len(score["validation_folds"]) == 3 for score in candidate["scores"].values())
    assert candidate["best_parameters"]["max_depth"] in {2, 4}
    assert trained["snapshot"]["configuration"]["models"][0]["parameters"]["max_depth"] == 10
    export = f"{latest}/results/{candidate['result_id']}/export?kind=configuration"
    assert client.get(export).status_code == 404
    assert client.post(latest + "/test", json={
        "configuration": {**configuration, "split": {"seed": 100}},
    }).status_code == 409
    assert client.post(latest + "/test", json={"configuration": configuration}).status_code == 202
    assert wait_for_run(client, identifiers[1])["status"] == "completed"
    assert client.post(latest + "/test", json={"configuration": configuration}).status_code == 202
    tested = client.get(latest).json()
    final, = tested["results"]
    assert final["result_id"] == candidate["result_id"]
    assert final["metrics"]
    metadata = client.get(export).json()
    assert metadata["result"]["effective_parameters"]["max_depth"] == candidate["best_parameters"]["max_depth"]
    assert metadata["snapshot"]["resolved_models"][0]["parameters"]["max_depth"] == candidate["best_parameters"]["max_depth"]
    assert metadata["training"]["requested_resolved_parameters"]["max_depth"] == 10
    assert metadata["training"]["selection_metric"] == "root_mean_squared_error"
    assert metadata["training"]["grid_combinations"] == 2
    assert metadata["training"]["validation_scores"]["root_mean_squared_error"]["validation_mean"] == (
        candidate["scores"]["root_mean_squared_error"]["validation_mean"]
    )
    assert "combinations" not in metadata["training"]
    assert metadata["snapshot"]["partition_digest"] == digests[0]
    assert metadata["tested_at"].replace("+00:00", "Z") == tested["tested_at"]
    assert client.post(path, json={
        "execution_id": str(uuid4()), "name": "Iterative", "configuration": configuration,
    }).status_code == 409


def test_req022_preflight_counts_gridded_and_fixed_pipelines(
    client: TestClient, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Apply preprocessing multiplicity and count refits separately from CV fits."""
    csv = "x,y\n" + "".join(f"{i},{i * 3 + 1}\n" for i in range(20))
    dataset_id = client.post("/api/datasets", files={"file": ("sample.csv", csv)}).json()["dataset_id"]
    configuration = {
        "dataset_id": dataset_id, "target": "y", "task": "regression",
        "models": [
            {"id": "linear", "name": "Linear", "model_id": "LinearRegression"},
            {"id": "tree", "name": "Tree", "model_id": "DecisionTreeRegressor",
             "search_space": {"max_depth": [2, 4], "min_samples_split": [2, 3]}},
        ],
        "preprocessing": [{"id": "raw", "name": "Raw"}, {"id": "scaled", "name": "Scaled", "numerical_scaler": "StandardScaler"}],
        "validation": {"strategy": "cv", "folds": 3},
    }
    monkeypatch.setattr(configuration_validation, "MAX_GRID_COMBINATIONS", 4)
    monkeypatch.setattr(configuration_validation, "EXPENSIVE_FIT_THRESHOLD", 34)
    result = client.post("/api/experiments/validate", json=configuration).json()
    assert result["ready"], result["issues"]
    assert result["workload"] == {
        "pipelines": 4, "grid_combinations": 8, "cv_fits": 30, "final_refits": 4,
        "total_fits": 34, "max_fits": client.get("/api/options").json()["limits"]["planned_fits"],
    }
    assert any(issue["code"] == "expensive_workload" and issue["severity"] == "warning" for issue in result["issues"])
    monkeypatch.setattr(configuration_validation, "MAX_PLANNED_FITS", 33)
    monkeypatch.setattr(configuration_validation, "MAX_GRID_COMBINATIONS", 3)
    over_budget = client.post("/api/experiments/validate", json=configuration).json()
    assert not over_budget["ready"]
    assert {issue["code"] for issue in over_budget["issues"]} == {"grid_combination_limit", "planned_fit_limit"}
    result = client.post("/api/experiments/validate", json={**configuration, "validation": {"strategy": "holdout"}}).json()
    assert any(issue["code"] == "grid_requires_cv" for issue in result["issues"])


def test_req021_test_failure_locks_and_retry_does_not_evaluate_again(
    client: TestClient, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Keep accepted testing exclusive even if the only test prediction fails."""
    csv = "x,y\n" + "".join(f"{i},{i * 3 + 1}\n" for i in range(20))
    dataset_id = client.post("/api/datasets", files={"file": ("sample.csv", csv)}).json()["dataset_id"]
    experiment_id, identifier = str(uuid4()), str(uuid4())
    experiment = f"/api/experiments/{experiment_id}"
    url = f"/api/executions/{identifier}"
    configuration = {
        "dataset_id": dataset_id, "target": "y", "task": "regression",
        "models": [{"id": "linear", "name": "Linear", "model_id": "LinearRegression"}],
    }
    request = {"name": "One test", "execution_id": identifier, "configuration": configuration}
    entered, release = Event(), Event()
    test_positions: list[list[int]] = []

    def failed_evaluation(
        pipeline: Pipeline, features: pd.DataFrame, target: pd.Series,
        task: str, limits: tuple[int, int] | None,
    ) -> None:
        """Pause the test worker so recovery requests see the active test stage."""
        test_positions.append([int(index) for index in features.index])
        entered.set()
        assert release.wait(5)
        raise CandidateFailure("prediction")

    monkeypatch.setattr(experiment_execution, "evaluate_candidate", failed_evaluation)
    assert client.post(experiment + "/executions", json=request).status_code == 202
    assert wait_for_run(client, identifier)["status"] == "trained"
    trained = client.get(url).json()
    assert trained["training_results"][0]["training_metrics"]["r2_score"] == pytest.approx(1)
    assert trained["tested_at"] is None and not test_positions
    assert client.delete(f"/api/datasets/{dataset_id}").status_code == 409
    try:
        assert client.post(url + "/test", json={"configuration": configuration}).status_code == 202
        assert entered.wait(5)
        active = client.get(url).json()
        assert active["status"] == "testing" and active["elapsed"] > trained["elapsed"]
        assert client.post(url + "/test", json={"configuration": configuration}).json()["status"] == "testing"
        assert client.delete(experiment).status_code == 409
        assert client.delete(f"/api/datasets/{dataset_id}", params={"confirm_execution": identifier}).status_code == 409
    finally:
        release.set()
    assert wait_for_run(client, identifier)["status"] == "completed"
    assert client.post(url + "/test", json={"configuration": configuration}).status_code == 202
    assert len(test_positions) == 1 and len(test_positions[0]) == 4
    final, = client.get(url).json()["results"]
    assert final["failure"] == "prediction" and final["metrics"] is None
    assert client.get(url + f"/results/{final['result_id']}/export?kind=configuration").status_code == 404
    assert client.post(experiment + "/executions", json={**request, "execution_id": str(uuid4())}).status_code == 409


def test_req014_preflight_ignores_feature_values_exclusive_to_the_holdout(client: TestClient) -> None:
    """Block training when observed feature values occur only on reserved rows."""
    # For five regression samples and seed 42, the one held-out position is 1.
    csv = "x,y\n,0\n100,1\n,2\n,3\n,4\n"
    dataset_id = client.post("/api/datasets", files={"file": ("sample.csv", csv)}).json()["dataset_id"]
    config = {
        "dataset_id": dataset_id, "target": "y", "task": "regression",
        "models": [{"id": "linear", "name": "Linear", "model_id": "LinearRegression"}],
        "split": {"seed": 42, "test_size": 0.2},
    }
    response = client.post("/api/experiments/validate", json=config)
    assert response.status_code == 200
    assert {issue["code"] for issue in response.json()["issues"]} == {"no_feature_values"}


def test_req015_failed_grid_retains_sanitized_combinations(client: TestClient) -> None:
    """Describe failed search combinations without exposing raw feature values."""
    csv = "x,y\n" + "".join(f"private-value-{i},{i * 3 + 1}\n" for i in range(20))
    dataset_id = client.post("/api/datasets", files={"file": ("sample.csv", csv)}).json()["dataset_id"]
    identifier = str(uuid4())
    configuration = {
        "dataset_id": dataset_id, "target": "y", "task": "regression",
        "models": [{"id": "tree", "name": "Tree", "model_id": "DecisionTreeRegressor",
                    "search_space": {"max_depth": [2, 4]}}],
        "validation": {"strategy": "cv", "folds": 3},
    }
    assert client.post(f"/api/experiments/{uuid4()}/executions", json={
        "execution_id": identifier, "name": "Failed grid", "configuration": configuration,
    }).status_code == 202
    assert wait_for_run(client, identifier)["status"] == "failed"
    response = client.get(f"/api/executions/{identifier}")
    assert "private-value" not in response.text
    failed, = response.json()["training_results"]
    assert failed["failure"] == "training" and failed["search_duration"] >= 0
    assert [(item["parameters"], item["failed"], item["rank"]) for item in failed["combinations"]] == [
        ({"max_depth": 2}, True, None), ({"max_depth": 4}, True, None),
    ]


def test_req021_dispatch_failure_keeps_previous_training_available(
    client: TestClient, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Release both phase reservations when no worker was dispatched."""
    csv = "x,y\n" + "".join(f"{i},{i * 3 + 1}\n" for i in range(20))
    dataset_id = client.post("/api/datasets", files={"file": ("sample.csv", csv)}).json()["dataset_id"]
    path = f"/api/experiments/{uuid4()}/executions"
    identifier = str(uuid4())
    configuration = {
        "dataset_id": dataset_id, "target": "y", "task": "regression",
        "models": [{"id": "linear", "name": "Linear", "model_id": "LinearRegression"}],
    }
    request = {"name": "Recoverable", "execution_id": identifier, "configuration": configuration}
    assert client.post(path, json=request).status_code == 202
    assert wait_for_run(client, identifier)["status"] == "trained"
    url = f"/api/executions/{identifier}"

    def unavailable(*args: object, **kwargs: object) -> None:
        """Report the same exception as an executor that has shut down."""
        raise RuntimeError

    with monkeypatch.context() as patch:
        patch.setattr(experiment_execution.workers, "submit", unavailable)
        assert client.post(path, json={**request, "execution_id": str(uuid4())}).status_code == 503
        assert client.post(url + "/test", json={"configuration": configuration}).status_code == 503
    assert client.get(url).json()["status"] == "trained"
    assert client.post(url + "/test", json={"configuration": configuration}).status_code == 202
    assert wait_for_run(client, identifier)["status"] == "completed"
