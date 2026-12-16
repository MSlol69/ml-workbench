"""Serialize a resolved result independently of storage and download delivery."""

from dataclasses import dataclass
from datetime import datetime
from json import dumps
from pathlib import Path
from typing import Literal, Protocol
from zipfile import ZipFile

from joblib import dump  # type: ignore[import-untyped]  # Joblib ships without a typing marker.
from sklearn.compose import ColumnTransformer
from sklearn.pipeline import Pipeline

import ml_workbench_normalization

from ..schemas.execution import CandidateResult, ExecutionSnapshot, ResolvedModel, TrainingResult

ExportKind = Literal["pipeline", "model", "preprocessing", "configuration"]


class ExportDestination(Protocol):
    """Describe the binary destination operations used by ZIP and JSON export."""

    def write(self, data: bytes, /) -> int: ...
    def flush(self) -> None: ...
    def close(self) -> None: ...


@dataclass(frozen=True)
class ExportSource:
    """Associate a fitted pipeline with its immutable training and result metadata."""

    pipeline: Pipeline
    snapshot: ExecutionSnapshot
    result: CandidateResult
    tested_at: datetime
    training: TrainingResult


def _needs_normalization(preprocessing: object) -> bool:
    """Detect references in the original transformer specification retained by sklearn."""
    return (
        isinstance(preprocessing, ColumnTransformer)
        and preprocessing.get_params(deep=True).get("categorical__normalize__func")
        is ml_workbench_normalization.normalize_categorical_values
    )


def _usage(kind: ExportKind) -> str:
    """Describe trusted loading and the input expected by this bundle kind."""
    operations: dict[ExportKind, str] = {
        "pipeline": "Call artifact.predict(raw_features).",
        "preprocessing": "Call artifact.transform(raw_features). Use its output with the model from the same result.",
        "model": "Call artifact.predict(transformed_features), using the preprocessing export from the same result.",
        "configuration": "",
    }
    return f"""ML Workbench {kind} export

Only extract and load trusted bundles. Joblib loading can execute arbitrary code.
Fitted state can retain training samples. Share the bundle accordingly.

Extract the bundle into a folder. Match the Python and library versions in
metadata.json under snapshot.versions (install the listed libraries with pip).
Run Python in the extracted folder so that any bundled module is importable:

    import joblib
    artifact = joblib.load("artifact.joblib")

Build raw_features as a pandas DataFrame with the column names, order and dtypes
in metadata.json under snapshot.features. Apply the same column dtype conversions
if reading new data from CSV. Use the original feature values before preprocessing.
{operations[kind]}
"""


def describe_result(source: ExportSource) -> dict[str, object]:
    """Describe the selected result without serializing any learned state."""
    snapshot, result = source.snapshot, source.result
    config = snapshot.configuration
    trained = source.training
    requested = next(model.parameters for model in snapshot.resolved_models if model.candidate_id == result.model_id)
    selected_config = config.model_copy(update={
        "models": [model for model in config.models if model.id == result.model_id],
        "preprocessing": [step for step in config.preprocessing if step.id == result.preprocessing_id],
    })
    selected_snapshot = snapshot.model_copy(update={
        "configuration": selected_config,
        "resolved_models": (ResolvedModel(candidate_id=result.model_id, parameters=trained.effective_parameters),),
    })
    estimator = source.pipeline.named_steps["model"]
    preprocessing = source.pipeline.named_steps["preprocessing"]
    names: list[str] | None = None
    count = getattr(estimator, "n_features_in_", None)
    if isinstance(preprocessing, ColumnTransformer):
        representation = "scipy_sparse" if preprocessing.sparse_output_ else "numpy_array"
        try:
            names = [str(name) for name in preprocessing.get_feature_names_out()]
        except (AttributeError, ValueError, NotImplementedError):
            # A transformer can provide valid features without publishing their output names.
            pass
    else:
        representation = "pandas_dataframe"
        names = [feature.name for feature in snapshot.features]
    return {
        "snapshot": selected_snapshot.model_dump(mode="json", exclude={"workload"}),
        "result": result.model_dump(mode="json", exclude={"plot", "message"}),
        "training": {
            "requested_resolved_parameters": requested,
            "best_parameters": trained.best_parameters,
            "selection_metric": trained.selection_metric,
            "folds": trained.folds,
            "duration": trained.duration,
            "search_duration": trained.search_duration,
            "metrics": trained.training_metrics,
            "validation_scores": {
                name: {
                    "train_mean": score.train_mean,
                    "train_std": score.train_std,
                    "validation_mean": score.validation_mean,
                    "validation_std": score.validation_std,
                }
                for name, score in trained.scores.items()
            },
            "grid_combinations": len(trained.combinations),
            "unavailable_combinations": sum(row.failed for row in trained.combinations),
            "warnings": trained.warnings,
        },
        "tested_at": source.tested_at.isoformat(),
        "estimator_type": type(estimator).__name__,
        "preprocessing_mode": "configured" if isinstance(preprocessing, ColumnTransformer) else "identity",
        "transformed_features": {"names": names, "count": None if count is None else int(count),
                                 "representation": representation},
        "split_strategy": "stratified_holdout" if config.task == "classification" else "shuffled_holdout",
    }


def write_export(destination: ExportDestination, kind: ExportKind, source: ExportSource) -> None:
    """Write configuration JSON or a trusted fitted ZIP to a caller-owned destination.

    Args:
        destination: Binary stream positioned at the start of the export.
        kind: Fitted artifact variant or standalone configuration.
        source: Consistently resolved fitted pipeline, snapshot and result.
    """
    preprocessing = source.pipeline.named_steps["preprocessing"]
    needs_runtime = kind in {"pipeline", "preprocessing"} and _needs_normalization(preprocessing)
    metadata = dumps({
        "schema_version": 1,
        "kind": kind,
        "format": "json" if kind == "configuration" else "joblib",
        "bundled_runtime_modules": ["ml_workbench_normalization"] if needs_runtime else [],
        **describe_result(source),
    }, ensure_ascii=False, allow_nan=False, indent=2).encode("utf-8")
    if kind == "configuration":
        destination.write(metadata)
        return

    artifacts = {
        "pipeline": source.pipeline,
        "model": source.pipeline.named_steps["model"],
        "preprocessing": preprocessing,
    }
    with ZipFile(destination, "w") as bundle:
        with bundle.open("artifact.joblib", "w", force_zip64=True) as artifact:
            dump(artifacts[kind], artifact)
        bundle.writestr("metadata.json", metadata)
        bundle.writestr("README.txt", _usage(kind))
        if needs_runtime:
            module = Path(ml_workbench_normalization.__file__)
            bundle.write(module, arcname=module.name)
