"""Verify that the browser-facing API cannot fit on the reserved samples."""

from uuid import uuid4

import pandas as pd
from fastapi.testclient import TestClient

from backend.ml_engine.experiments.holdout import holdout_rows
from tests.backend.test_execution_api import client, run_store, wait_for_run


def test_req014_req015_req021_holdout_changes_leave_workbench_selection_unchanged(client: TestClient) -> None:
    """Change only holdout features and targets and compare all train-fold metrics."""
    split = {"test_size": .25, "seed": 31}
    total = 48
    _, heldout = holdout_rows(pd.Series(range(total)), "regression", .25, 31)
    heldout_positions = set(heldout)
    trained_summaries: list[object] = []
    final_scores: list[float] = []

    for perturb_holdout in (False, True):
        rows = ["x,y"]
        for i in range(total):
            x, y = i, i ** 2 + i
            if perturb_holdout and i in heldout_positions:
                x += 10**5
                y += 10**8
            rows.append(f"{x},{y}")
        uploaded = client.post("/api/datasets", files={"file": ("isolation.csv", "\n".join(rows))})
        assert uploaded.status_code == 201
        configuration = {
            "dataset_id": uploaded.json()["dataset_id"], "target": "y", "task": "regression", "split": split,
            "validation": {"strategy": "cv", "folds": 4, "shuffle": True, "seed": 17},
            "models": [{
                "id": "tree", "name": "Tree", "model_id": "DecisionTreeRegressor",
                "search_space": {"max_depth": [1, 3, 5], "min_samples_split": [2, 4]},
            }],
            "preprocessing": [{"id": "scaled", "name": "Scaled", "numerical_scaler": "StandardScaler"}],
        }
        name = "Changed holdout" if perturb_holdout else "Original holdout"
        execution = str(uuid4())
        accepted = client.post(f"/api/experiments/{uuid4()}/executions", json={
            "name": name, "execution_id": execution, "configuration": configuration,
        })
        assert accepted.status_code == 202
        assert wait_for_run(client, execution)["status"] == "trained"
        path = f"/api/executions/{execution}"
        run = client.get(path).json()
        assert run["results"] == []
        candidate, = run["training_results"]
        assert candidate["failure"] is None
        trained_summaries.append(
            (candidate["scores"], candidate["best_parameters"], candidate["effective_parameters"],
             candidate["combinations"]),
        )
        assert client.get(path + f"/results/{candidate['result_id']}/export?kind=pipeline").status_code == 404
        assert client.post(path + "/test", json={"configuration": configuration}).status_code == 202
        assert wait_for_run(client, execution)["status"] == "completed"
        outcome, = client.get(path).json()["results"]
        assert outcome["result_id"] == candidate["result_id"]
        final_scores.append(float(outcome["metrics"]["root_mean_squared_error"]))

    assert trained_summaries[0] == trained_summaries[1]
    assert final_scores[1] > final_scores[0] + 10**7
