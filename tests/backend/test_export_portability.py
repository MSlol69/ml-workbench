"""Verify REQ-011 exports in a Python process with the repository excluded."""
from io import BytesIO
from pathlib import Path
from subprocess import run
from sys import executable
from time import monotonic, sleep
from uuid import UUID, uuid4
from zipfile import ZipFile

import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient

from backend.app.api import datasets, execution
from backend.app.core.dataset_store import DatasetStore
from backend.app.core.execution_store import ExecutionStore
from backend.app.main import app


_STANDALONE_CHECK = """
import sys
from importlib.util import find_spec
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from scipy.sparse import issparse

repo = Path(sys.argv[1]).resolve()
# Permit installed dependencies when the virtual environment lives in the checkout.
sys.path[:] = [entry for entry in sys.path if not Path(entry).resolve().is_relative_to(repo)
               or "site-packages" in Path(entry).parts]
assert find_spec("backend") is None

def load_bundle(kind):
    bundle = Path(kind).resolve()
    assert not bundle.is_relative_to(repo)
    sys.path.insert(0, str(bundle))
    try:
        return joblib.load(bundle / "artifact.joblib")
    finally:
        sys.path.pop(0)
        # A previous bundle must not supply a runtime missing from this one.
        sys.modules.pop("ml_workbench_normalization", None)

pipeline = load_bundle("pipeline")
model = load_bundle("model")
preprocessing = load_bundle("preprocessing")
assert "backend" not in sys.modules
features = pd.DataFrame({"x": [2, 9]})
if sys.argv[2] != "raw":
    features["x"] = [np.nan, 9.]
    features["category"] = pd.Series(["unseen", pd.NA], dtype="string")
transformed = preprocessing.transform(features)
assert issparse(transformed) == (sys.argv[2] == "sparse")
expected = np.load("expected.npz")
np.testing.assert_allclose(pipeline.predict(features), expected["predictions"], atol=1e-10)
np.testing.assert_allclose(model.predict(transformed), expected["predictions"], atol=1e-10)
np.testing.assert_allclose(
    transformed.toarray() if issparse(transformed) else transformed, expected["features"], atol=1e-10,
)
"""


@pytest.mark.parametrize("representation", ["raw", "dense", "sparse"])
def test_fitted_exports_load_without_workbench_source(
    representation: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Train through HTTP, export all fitted kinds, and compare to the server's original pipeline."""
    store = ExecutionStore()
    monkeypatch.setattr(execution, "execution_store", store)
    monkeypatch.setattr(datasets, "store", DatasetStore())
    raw = representation == "raw"
    if raw:
        csv = "x,y\n" + "".join(f"{i},{3 * i + 1}\n" for i in range(60))
        estimator = "LinearRegression"
        preprocessing: list[dict[str, str]] = []
    else:
        csv = "x,category,y\n" + "".join(f"{i},category{i % 15},{i % 2}\n" for i in range(60))
        estimator = "DecisionTreeClassifier"
        preprocessing = [{
            "id": "prepared", "name": "Prepared", "numerical_scaler": "StandardScaler",
            "missing_numerical_values": "median", "missing_categorical_values": "constant",
            "categorical_encoding": "OneHotEncoder" if representation == "sparse" else "OrdinalEncoder",
        }]

    exec_id = uuid4()
    with TestClient(app) as client:
        upload = client.post("/api/datasets", files={"file": ("sample.csv", csv)})
        assert upload.status_code == 201, upload.text
        accepted = client.post(f"/api/experiments/{uuid4()}/executions", json={
            "execution_id": str(exec_id), "name": "Standalone",
            "configuration": {
                "dataset_id": upload.json()["dataset_id"], "target": "y",
                "task": "regression" if raw else "classification",
                "models": [{"id": "choice", "name": "Choice", "model_id": estimator}],
                "preprocessing": preprocessing,
            },
        })
        assert accepted.status_code == 202, accepted.text
        url = f"/api/executions/{exec_id}"
        deadline = monotonic() + 10
        while (detail := client.get(url).json())["status"] == "running" and monotonic() < deadline:
            sleep(.02)
        assert detail["status"] == "trained", detail
        assert client.post(url + "/test", json={"configuration": detail["snapshot"]["configuration"]}).status_code == 202
        deadline = monotonic() + 10
        while (detail := client.get(url).json())["status"] == "testing" and monotonic() < deadline:
            sleep(.02)
        assert detail["status"] == "completed", detail
        result_id = UUID(detail["results"][0]["result_id"])
        for kind in ("pipeline", "preprocessing", "model"):
            download = client.get(f"{url}/results/{result_id}/export", params={"kind": kind})
            assert download.status_code == 200, download.text
            with ZipFile(BytesIO(download.content)) as bundle:
                bundle.extractall(tmp_path / kind)

    original = store.pipeline(exec_id, result_id)
    features = pd.DataFrame({"x": [2, 9]})
    if not raw:
        features["x"] = [np.nan, 9.]
        features["category"] = pd.Series(["unseen", pd.NA], dtype="string")
    values = original[:-1].transform(features)
    np.savez(
        tmp_path / "expected.npz",
        predictions=original.predict(features),
        features=values.toarray() if hasattr(values, "toarray") else np.asarray(values),
    )
    repository = Path(__file__).resolve().parents[2]
    checked = run(
        [executable, "-I", "-c", _STANDALONE_CHECK, str(repository), representation],
        cwd=tmp_path, capture_output=True, text=True, timeout=30, check=False,
    )
    assert checked.returncode == 0, checked.stderr
