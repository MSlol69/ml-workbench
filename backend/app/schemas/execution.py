"""Define execution input, immutable snapshot shape, and public result metadata."""
from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from backend.ml_engine.evaluation.visualization import EvaluationPlot
from backend.ml_engine.experiments.experiment_result import FailureStage

from .experiment_configuration import ExperimentConfiguration, ParameterValue

ExecutionStatus = Literal["running", "completed", "failed"]
ExperimentName = str


class RenameExperiment(BaseModel):
    """Distinguish mutable display names from frozen training labels."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    name: ExperimentName = Field(strict=True, min_length=1, max_length=120)


class ExecutionRequest(RenameExperiment):
    """Use a stable client-generated ID to make retrying a submission idempotent."""

    execution_id: UUID
    configuration: ExperimentConfiguration


class FeatureSchema(BaseModel):
    """Record the exact name and dtype of an ordered model input."""

    name: str
    dtype: str


class ResolvedModel(BaseModel):
    """Associate the estimator's actual constructor parameters with its candidate ID."""

    candidate_id: str
    parameters: dict[str, ParameterValue]


class ExecutionSnapshot(BaseModel):
    """Describe training inputs separately from lifecycle state and later renames."""

    execution_id: UUID
    experiment_id: UUID
    original_name: str
    filename: str
    dataset_rows: int
    dataset_columns: int
    original_size_bytes: int
    dataset_uploaded_at: datetime
    created_at: datetime
    configuration: ExperimentConfiguration
    features: tuple[FeatureSchema, ...]
    resolved_models: tuple[ResolvedModel, ...]
    train_rows: int
    test_rows: int
    versions: dict[str, str]


class CandidateIdentity(BaseModel):
    """Identify a candidate independently of user names and display order."""

    result_id: UUID
    model_id: str
    preprocessing_id: str | None
    model_name: str
    preprocessing_name: str


class CandidateResult(CandidateIdentity):
    """Publish metrics or a safe reason without serializing the fitted artifact."""

    duration: float
    metrics: dict[str, float | None] | None = None
    plot: EvaluationPlot | None = None
    failure: FailureStage | None = None
    message: str | None = None


class ExecutionSummary(BaseModel):
    """Provide authoritative lifecycle and progress for navigation and recovery."""

    execution_id: UUID
    experiment_id: UUID
    dataset_id: UUID
    name: str
    status: ExecutionStatus
    total: int
    completed: int
    successful: int
    failed: int
    current: CandidateIdentity | None = None
    elapsed: float


class ExecutionDetail(ExecutionSummary):
    """Attach the historical training configuration and finished candidate records."""

    snapshot: ExecutionSnapshot
    results: tuple[CandidateResult, ...]
    message: str | None = None
