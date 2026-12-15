"""Exercise process-local execution contracts through the public FastAPI routes."""
from threading import Event
from time import monotonic, sleep
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient

from backend.app.api import datasets, execution
from backend.app.core.dataset_store import DatasetStore
from backend.app.core.execution_store import ExecutionStore
from backend.app.schemas.execution import CandidateIdentity
from backend.app.main import app


@pytest.fixture
def client(monkeypatch: pytest.MonkeyPatch) -> TestClient:
    """Isolate resident inputs from other API tests."""
    monkeypatch.setattr(datasets, "store", DatasetStore())
    run_store = ExecutionStore()
    monkeypatch.setattr(execution, "execution_store", run_store)
    monkeypatch.setattr(datasets, "execution_store", run_store)
    return TestClient(app)


def test_partial_results_idempotency_snapshot_and_cleanup(client: TestClient) -> None:
    """REQ-006–010, REQ-013, REQ-019: one raw candidate fails and one encoded candidate completes."""
    csv = "x,colour,unused,y\n" + "".join(f"{i},{'blue' if i % 2 else 'red'},n,{i % 2}\n" for i in range(30))
    dataset_id = client.post("/api/datasets", files={"file": ("sample.csv", csv)}).json()["dataset_id"]
    experiment_id, execution_id = str(uuid4()), str(uuid4())
    data = {
        "execution_id": execution_id, "name": "Trial",
        "configuration": {
            "dataset_id": dataset_id, "target": "y", "task": "classification", "excluded_columns": ["unused"],
            "models": [{"id": "tree", "name": "Tree", "model_id": "DecisionTreeClassifier"}],
            "preprocessing": [{"id": "raw", "name": "Raw"},
                              {"id": "encoded", "name": "Encoded", "categorical_encoding": "OneHotEncoder"}],
        },
    }
    path = f"/api/experiments/{experiment_id}/executions"
    accepted = client.post(path, json=data)
    assert accepted.status_code == 202, accepted.text
    assert client.post(path, json=data).json()["execution_id"] == execution_id
    run_url = f"/api/executions/{execution_id}"
    deadline = monotonic() + 10
    while (run := client.get(run_url).json())["status"] == "running" and monotonic() < deadline:
        sleep(.02)
    assert (run["status"], run["completed"], run["successful"], run["failed"]) == ("completed", 2, 1, 1)
    assert [candidate["failure"] for candidate in run["results"]] == ["training", None]
    assert len({candidate["result_id"] for candidate in run["results"]}) == 2
    assert [item["name"] for item in run["snapshot"]["features"]] == ["x", "colour"]
    assert run["snapshot"]["features"][0]["dtype"] == "int64"
    assert run["snapshot"]["resolved_models"][0]["parameters"]["max_depth"] == 20
    assert client.post(path, json={**data, "execution_id": str(uuid4())}).status_code == 409
    assert client.patch(f"/api/datasets/{dataset_id}/target", json={"target": "x"}).status_code == 200
    assert client.get(run_url).json()["snapshot"] == run["snapshot"]
    assert client.delete(f"/api/datasets/{dataset_id}").status_code == 409
    assert client.delete(f"/api/datasets/{dataset_id}", params={"confirm_execution": execution_id}).status_code == 204
    assert client.get(run_url).status_code == 404


def test_analysis_trains_without_models_and_preserves_full_scope(client: TestClient) -> None:
    """REQ-020: statistics use all parsed rows or exactly the requested training partition."""
    csv = "x,z,y\n" + "".join(f"{i},{-i},{i % 2}\n" for i in range(20))
    dataset_id = client.post("/api/datasets", files={"file": ("sample.csv", csv)}).json()["dataset_id"]
    path = f"/api/datasets/{dataset_id}"
    assert client.post(path + "/statistics", json={}).json()["rows"] == 20
    config = {"scope": "training", "task": "classification", "target": "y",
              "split": {"test_size": .22, "seed": 42}}
    stats = client.post(path + "/statistics", json=config)
    assert stats.status_code == 200, stats.text
    assert stats.json()["rows"] == 15
    response = client.post(path + "/analysis", json={**config, "method": "correlation", "columns": ["x", "z"]})
    cells = response.json()["result"]["correlations"]
    assert cells[1]["value"] == pytest.approx(-1)
    assert cells[1]["observations"] == 15
    assert client.post(path + "/analysis", json={**config, "method": "scatter", "columns": ["x", "missing"]}).status_code == 422

def wait_for_run(client: TestClient, execution_id: str) -> dict[str, object]:
    """Wait for a short real worker run without assuming scheduler timing."""
    from pydantic import TypeAdapter

    deadline = monotonic() + 10
    path = f"/api/executions/{execution_id}"
    while monotonic() < deadline:
        response = client.get(path)
        assert response.status_code == 200
        payload = TypeAdapter(dict[str, object]).validate_python(response.json())
        if payload["status"] != "running":
            return payload
        sleep(.02)
    pytest.fail("The worker did not report a terminal status.")


def test_running_progress_blocks_deletion_and_capacity(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    """REQ-007 and REQ-017: a real candidate is active, health responds and deletion stays guarded."""
    reached = Event()
    release = Event()

    class PausedStore(ExecutionStore):
        """Pause the training worker after publishing its current candidate."""

        def start_candidate(self, execution_id: UUID, candidate: CandidateIdentity) -> None:
            super().start_candidate(execution_id, candidate)
            reached.set()
            assert release.wait(5)

    store = PausedStore(max_concurrent=1)
    monkeypatch.setattr(execution, "execution_store", store)
    monkeypatch.setattr(datasets, "execution_store", store)
    csv = "x,y\n" + "".join(f"{i},{i * 3 + 1}\n" for i in range(13))
    dataset_id = client.post("/api/datasets", files={"file": ("sample.csv", csv)}).json()["dataset_id"]
    identifier = str(uuid4())
    configuration = {
        "dataset_id": dataset_id, "target": "y", "task": "regression",
        "models": [{"id": "linear", "name": "Linear", "model_id": "LinearRegression"}],
    }
    experiment_id = str(uuid4())
    request = {"execution_id": identifier, "name": "Linear run", "configuration": configuration}
    try:
        assert client.post(f"/api/experiments/{experiment_id}/executions", json=request).status_code == 202
        assert reached.wait(5)
        assert client.get("/api/health").status_code == 200
        running = client.get(f"/api/executions/{identifier}").json()
        assert running["status"] == "running"
        assert (running["completed"], running["total"], running["current"]["model_id"]) == (0, 1, "linear")
        assert client.delete(f"/api/datasets/{dataset_id}").status_code == 409
        assert client.delete(f"/api/experiments/{experiment_id}").status_code == 409
        assert client.post(f"/api/experiments/{uuid4()}/executions", json={
            **request, "execution_id": str(uuid4()), "name": "Other run",
        }).status_code == 429
    finally:
        release.set()
    assert wait_for_run(client, identifier)["status"] == "completed"
    run = client.get(f"/api/executions/{identifier}").json()
    result = run["results"][0]
    assert result["metrics"]["mean_absolute_error"] == pytest.approx(0, abs=1e-10)
    assert result["metrics"]["r2_score"] == pytest.approx(1)
    test_targets = {point[0] for point in result["plot"]["points"]}
    assert len(test_targets) == 3
    # Compare EDA with the exact complement of actual holdout targets, independent of sklearn's RNG.
    remaining = [i for i in range(13) if i * 3 + 1 not in test_targets]
    stats = client.post(f"/api/datasets/{dataset_id}/statistics", json={
        "scope": "training", "task": "regression", "target": "y",
    }).json()
    assert stats["rows"] == len(remaining)
    assert stats["columns"][0]["mean"] == pytest.approx(sum(remaining) / len(remaining))
    assert result["preprocessing_id"] is None
    assert store.pipeline(UUID(identifier), UUID(result["result_id"])) is not None
    assert client.patch(f"/api/experiments/{experiment_id}/name", json={"name": "Updated"}).status_code == 204
    renamed = client.get(f"/api/executions/{identifier}").json()
    assert renamed["name"] == "Updated"
    assert renamed["snapshot"]["original_name"] == "Linear run"
    assert client.delete(f"/api/experiments/{experiment_id}").status_code == 204
    assert client.get(f"/api/executions/{identifier}").status_code == 404


def test_all_failures_remain_retryable_and_invalid_split_rejected(client: TestClient) -> None:
    """REQ-006 and REQ-007: retry an all-failure run with an edited feature selection."""
    csv = "x,text,y\n" + "".join(f"{i},sample,{i % 2}\n" for i in range(18))
    dataset_id = client.post("/api/datasets", files={"file": ("sample.csv", csv)}).json()["dataset_id"]
    path = f"/api/experiments/{uuid4()}/executions"
    configuration: dict[str, object] = {
        "dataset_id": dataset_id, "target": "y", "task": "classification",
        "models": [{"id": "tree", "name": "Tree", "model_id": "DecisionTreeClassifier"}],
        "split": {"test_size": .01, "seed": 42},
    }
    request = {"execution_id": str(uuid4()), "name": "Retry", "configuration": configuration}
    invalid = client.post(path, json=request)
    assert invalid.status_code == 422
    assert invalid.json()["detail"]["issues"][0]["code"] == "infeasible_split"
    configuration["split"] = {"test_size": .25, "seed": 42}
    assert client.post(path, json=request).status_code == 202
    identifier = str(request["execution_id"])
    failed = wait_for_run(client, identifier)
    assert failed["status"] == "failed"
    result = client.get(f"/api/executions/{identifier}").json()["results"][0]
    assert result["failure"] == "training"
    assert "sample" not in result["message"]
    configuration["excluded_columns"] = ["text"]
    retry_id = str(uuid4())
    assert client.post(path, json={**request, "execution_id": retry_id}).status_code == 202
    assert wait_for_run(client, retry_id)["status"] == "completed"

def test_json_budget_rejects_oversized_configuration(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    """Reject oversized configuration bodies before JSON decoding."""
    from backend.app.core import request_limits

    monkeypatch.setattr(request_limits, "MAX_JSON_BYTES", 24)
    response = client.post("/api/experiments/validate", content='{"models":' + " " * 32 + "[]}")
    assert response.status_code == 413
    assert "24 byte limit" in response.json()["detail"]
    assert client.post("/api/experiments/validate", json={}).status_code == 200

def test_artifact_budget_returns_safe_resource_failure(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    """A pipeline that exceeds the retained artifact budget does not become an exportable result."""
    store = ExecutionStore(max_bytes=1)
    monkeypatch.setattr(execution, "execution_store", store)
    csv = "x,y\n1,2\n2,3\n3,4\n4,5\n5,6\n"
    dataset_id = client.post("/api/datasets", files={"file": ("sample.csv", csv)}).json()["dataset_id"]
    identifier = str(uuid4())
    response = client.post(f"/api/experiments/{uuid4()}/executions", json={
        "execution_id": identifier, "name": "Resource budget", "configuration": {
            "dataset_id": dataset_id, "target": "y", "task": "regression",
            "models": [{"id": "linear", "name": "Linear", "model_id": "LinearRegression"}],
        },
    })
    assert response.status_code == 202
    assert wait_for_run(client, identifier)["status"] == "failed"
    result = client.get(f"/api/executions/{identifier}").json()["results"][0]
    assert result["failure"] == "resource" and result["metrics"] is None
