"""Exercise process-local execution contracts through the public FastAPI routes."""
from __future__ import annotations

from asyncio import run
from concurrent.futures import ThreadPoolExecutor
from io import BytesIO
from json import loads
from threading import BoundedSemaphore, Event
from time import monotonic, sleep
from typing import TYPE_CHECKING
from uuid import UUID, uuid4
from zipfile import ZipFile

import pytest
from fastapi.testclient import TestClient
from starlette.requests import ClientDisconnect
from starlette.types import Message, Scope

from backend.app.api import datasets, execution
from backend.app.core.dataset_store import DatasetStore
from backend.app.core.execution_store import ExecutionStore
from backend.app.schemas.execution import CandidateIdentity
from backend.app.main import app

if TYPE_CHECKING:
    from backend.app.services.result_export import ExportDestination, ExportKind, ExportSource


@pytest.fixture
def run_store(monkeypatch: pytest.MonkeyPatch) -> ExecutionStore:
    """Provide an isolated store to the execution and dataset routes."""
    monkeypatch.setattr(datasets, "store", DatasetStore())
    store = ExecutionStore()
    monkeypatch.setattr(execution, "execution_store", store)
    monkeypatch.setattr(datasets, "execution_store", store)
    return store


@pytest.fixture
def client(run_store: ExecutionStore) -> TestClient:
    """Exercise HTTP routes with the isolated stores installed."""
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
    assert (run["status"], run["completed"], run["successful"], run["failed"]) == ("trained", 2, 1, 1)
    assert [candidate["failure"] for candidate in run["training_results"]] == ["training", None]
    assert len({candidate["result_id"] for candidate in run["training_results"]}) == 2
    assert run["results"] == []
    assert [item["name"] for item in run["snapshot"]["features"]] == ["x", "colour"]
    assert run["snapshot"]["features"][0]["dtype"] == "int64"
    assert run["snapshot"]["resolved_models"][0]["parameters"]["max_depth"] == 20
    assert client.patch(f"/api/datasets/{dataset_id}/target", json={"target": "x"}).status_code == 200
    assert client.post(run_url + "/test", json={"configuration": data["configuration"]}).status_code == 202
    assert wait_for_run(client, execution_id)["status"] == "completed"
    tested = client.get(run_url).json()["results"]
    assert [item["result_id"] for item in tested] == [run["training_results"][1]["result_id"]]
    assert tested[0]["metrics"]
    assert client.post(path, json={**data, "execution_id": str(uuid4())}).status_code == 409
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

@pytest.fixture
def export_path(client: TestClient) -> tuple[str, str, str]:
    """Train a failing Raw candidate and a successful encoded candidate."""
    csv = "x,colour,y\n" + "".join(f"{i},{'blue' if i % 2 else 'red'},{i % 2}\n" for i in range(24))
    dataset_id = client.post("/api/datasets", files={"file": ("sample.csv", csv)}).json()["dataset_id"]
    execution_id, experiment_id = str(uuid4()), str(uuid4())
    response = client.post(f"/api/experiments/{experiment_id}/executions", json={
        "execution_id": execution_id, "name": "Frozen name",
        "configuration": {
            "dataset_id": dataset_id, "task": "classification", "target": "y",
            "models": [{"id": "tree", "name": '../Tree \"β\"', "model_id": "DecisionTreeClassifier",
                        "parameters": {"max_depth": 2}}],
            "preprocessing": [{"id": "raw", "name": "Raw"},
                              {"id": "encoded", "name": "Encoded", "categorical_encoding": "OneHotEncoder"}],
        },
    })
    assert response.status_code == 202, response.text
    base = f"/api/executions/{execution_id}"
    assert wait_for_run(client, execution_id)["status"] == "trained"
    assert client.post(base + "/test", json={"configuration": response.json()["snapshot"]["configuration"]}).status_code == 202
    assert wait_for_run(client, execution_id)["status"] == "completed"
    detail = client.get(base).json()
    failed = detail["training_results"][0]
    successful, = detail["results"]
    assert failed["failure"] and successful["metrics"]
    return experiment_id, f"{base}/results/{successful['result_id']}/export", f"{base}/results/{failed['result_id']}/export"


def test_req011_export_metadata(client: TestClient, export_path: tuple[str, str, str]) -> None:
    """Export the selected candidate's original configuration and result after a rename."""
    experiment_id, path, _ = export_path
    assert client.patch(f"/api/experiments/{experiment_id}/name", json={"name": "Renamed"}).status_code == 204
    for kind in ("pipeline", "model", "preprocessing", "configuration"):
        response = client.get(path, params={"kind": kind})
        assert response.status_code == 200
        assert response.headers["cache-control"] == "no-store"
        extension = "json" if kind == "configuration" else "zip"
        filename = f"ml-workbench-{path.split('/')[-2]}-{kind}.{extension}"
        assert response.headers["content-disposition"] == f'attachment; filename="{filename}"'
        if kind == "configuration":
            assert response.headers["content-type"] == "application/json"
            metadata = response.json()
        else:
            assert response.headers["content-type"] == "application/zip"
            with ZipFile(BytesIO(response.content)) as bundle:
                assert {"artifact.joblib", "metadata.json", "README.txt"} <= set(bundle.namelist())
                assert ("ml_workbench_normalization.py" in bundle.namelist()) == (kind != "model")
                assert b"trusted" in bundle.read("README.txt").lower()
                metadata = loads(bundle.read("metadata.json"))
        assert metadata["schema_version"] == 1
        assert metadata["kind"] == kind
        assert metadata["snapshot"]["original_name"] == "Frozen name"
        assert [feature["name"] for feature in metadata["snapshot"]["features"]] == ["x", "colour"]
        assert metadata["snapshot"]["versions"]["joblib"]
        assert metadata["result"]["result_id"] == path.split("/")[-2]
        assert metadata["result"]["metrics"]
        assert metadata["estimator_type"] == "DecisionTreeClassifier"
        assert metadata["split_strategy"] == "stratified_holdout"
        assert metadata["transformed_features"]["count"] == len(metadata["transformed_features"]["names"])
        assert metadata["transformed_features"]["representation"] in {"numpy_array", "scipy_sparse"}
        assert metadata["snapshot"]["resolved_models"][0]["parameters"]["max_depth"] == 2
        assert "plot" not in metadata["result"]


def test_req013_export_scope(client: TestClient, export_path: tuple[str, str, str]) -> None:
    """Validate kinds and deny failed results and unknown or mismatched IDs."""
    _, path, failed_path = export_path
    assert client.get(path).status_code == 422
    assert client.get(path, params={"kind": "unknown"}).status_code == 422
    _, _, _, execution_id, _, result_id, _ = path.split("/")
    assert client.get(path.replace(result_id, "invalid"), params={"kind": "pipeline"}).status_code == 422
    other_execution = str(uuid4())
    snapshot = client.get(f"/api/executions/{execution_id}").json()["snapshot"]
    response = client.post(f"/api/experiments/{uuid4()}/executions", json={
        "execution_id": other_execution, "name": "Separate experiment", "configuration": snapshot["configuration"],
    })
    assert response.status_code == 202
    assert wait_for_run(client, other_execution)["status"] == "trained"
    assert client.post(f"/api/executions/{other_execution}/test", json={
        "configuration": snapshot["configuration"],
    }).status_code == 202
    assert wait_for_run(client, other_execution)["status"] == "completed"
    paths = (
        failed_path, path.replace(execution_id, str(uuid4())),
        path.replace(execution_id, other_execution), path.replace(result_id, str(uuid4())),
    )
    for unavailable in paths:
        for kind in ("pipeline", "configuration"):
            assert client.get(unavailable, params={"kind": kind}).status_code == 404


def test_req013_export_survives_concurrent_deletion(
    client: TestClient, export_path: tuple[str, str, str], monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A download that acquired the artifact can finish after deletion."""
    from backend.app.core import export_transport
    from backend.app.services.result_export import write_export

    experiment_id, path, _ = export_path
    entered, release = Event(), Event()

    def paused_write(destination: ExportDestination, kind: ExportKind, source: ExportSource) -> None:
        """Pause outside the store lock with the resolved fitted reference."""
        entered.set()
        assert release.wait(5)
        write_export(destination, kind, source)

    monkeypatch.setattr(export_transport, "_slots", BoundedSemaphore(1))
    monkeypatch.setattr(export_transport, "write_export", paused_write)
    with ThreadPoolExecutor(max_workers=1) as pool:
        pending = pool.submit(client.get, path, params={"kind": "pipeline"})
        try:
            assert entered.wait(5)
            assert client.get(path, params={"kind": "pipeline"}).status_code == 429
            assert client.delete(f"/api/experiments/{experiment_id}").status_code == 204
            assert client.get(path, params={"kind": "pipeline"}).status_code == 404
        finally:
            release.set()
        assert pending.result(timeout=5).status_code == 200
    assert client.get(path, params={"kind": "pipeline"}).status_code == 404


def test_req011_export_size_limit_releases_capacity(
    client: TestClient, export_path: tuple[str, str, str], monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Reject ZIPs exceeding the byte budget, including their archive overhead."""
    from backend.app.core import export_transport

    _, path, _ = export_path
    params = {"kind": "pipeline"}
    expected = client.get(path, params=params)
    assert expected.status_code == 200
    with monkeypatch.context() as limited:
        limited.setattr(export_transport, "MAX_EXPORT_BYTES", len(expected.content) - 1)
        refused = client.get(path, params=params)
        assert refused.status_code == 413
        assert "size limit" in refused.json()["detail"]
    assert client.get(path, params=params).status_code == 200


def test_req011_serialization_failure_preserves_fitted_artifact(
    client: TestClient, run_store: ExecutionStore, export_path: tuple[str, str, str], monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Keep the original fitted reference and suppress private serializer errors."""
    from backend.app.core import export_transport

    _, path, _ = export_path
    _, _, _, execution_id, _, result_id, _ = path.split("/")
    pipeline = run_store.pipeline(UUID(execution_id), UUID(result_id))

    def fail_write(destination: ExportDestination, kind: ExportKind, source: ExportSource) -> None:
        destination.write(b"incomplete")
        raise RuntimeError("private serializer diagnostic")

    with monkeypatch.context() as broken:
        broken.setattr(export_transport, "write_export", fail_write)
        response = client.get(path, params={"kind": "pipeline"})
        assert response.status_code == 500
        assert "private serializer diagnostic" not in response.text

    assert run_store.pipeline(UUID(execution_id), UUID(result_id)) is pipeline
    assert client.get(path, params={"kind": "pipeline"}).status_code == 200


def test_req011_export_releases_capacity_after_send_failure(
    client: TestClient, export_path: tuple[str, str, str], monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Simulate a disconnect while streaming and check that another request can use the slot."""
    from backend.app.core import export_transport

    monkeypatch.setattr(export_transport, "_slots", BoundedSemaphore(1))
    _, path, _ = export_path
    scope: Scope = {
        "type": "http", "asgi": {"version": "3.0", "spec_version": "2.4"},
        "http_version": "1.1", "method": "GET", "path": path, "query_string": b"kind=pipeline",
        "headers": [],
    }

    async def receive() -> Message:
        """Supply the empty GET request body."""
        return {"type": "http.request", "body": b"", "more_body": False}

    async def send(message: Message) -> None:
        """Close the simulated connection as soon as the server sends the first body bytes."""
        if message["type"] == "http.response.body":
            raise OSError("Client disconnected")

    with pytest.raises(ClientDisconnect):
        run(app(scope, receive, send))
    assert client.get(path, params={"kind": "pipeline"}).status_code == 200


def wait_for_run(client: TestClient, execution_id: str) -> dict[str, object]:
    """Wait for a short real worker run without assuming scheduler timing."""
    from pydantic import TypeAdapter

    deadline = monotonic() + 10
    path = f"/api/executions/{execution_id}"
    while monotonic() < deadline:
        response = client.get(path)
        assert response.status_code == 200
        payload = TypeAdapter(dict[str, object]).validate_python(response.json())
        if payload["status"] not in ("running", "testing"):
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
    assert wait_for_run(client, identifier)["status"] == "trained"
    assert client.post(f"/api/executions/{identifier}/test", json={"configuration": configuration}).status_code == 202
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
    result = client.get(f"/api/executions/{identifier}").json()["training_results"][0]
    assert result["failure"] == "training"
    assert "sample" not in result["message"]
    configuration["excluded_columns"] = ["text"]
    retry_id = str(uuid4())
    assert client.post(path, json={**request, "execution_id": retry_id}).status_code == 202
    assert wait_for_run(client, retry_id)["status"] == "trained"
    assert client.post(f"/api/executions/{retry_id}/test", json={"configuration": configuration}).status_code == 202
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
    result = client.get(f"/api/executions/{identifier}").json()["training_results"][0]
    assert result["failure"] == "resource" and not result["effective_parameters"]
