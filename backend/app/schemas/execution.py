"""Define execution input, immutable snapshot shape, and public result metadata."""
from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from backend.ml_engine.evaluation.visualization import EvaluationPlot
from backend.ml_engine.experiments.experiment_result import FailureStage
from backend.ml_engine.experiments.model_selection import GridCombination, ScoreSummary

from .experiment_configuration import ExperimentConfiguration, ParameterValue, Workload

ExecutionStatus = Literal["running", "trained", "testing", "completed", "failed"]
ExperimentName = str


class RenameExperiment(BaseModel):
    """Distinguish mutable display names from frozen training labels."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    name: ExperimentName = Field(strict=True, min_length=1, max_length=120)


class ExecutionRequest(RenameExperiment):
    """Use a stable client-generated ID to make retrying a submission idempotent."""

    execution_id: UUID
    configuration: ExperimentConfiguration


class FinalTestRequest(BaseModel):
    """Verify that the current normalized draft still matches the trained snapshot."""

    model_config = ConfigDict(extra="forbid")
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
    partition_digest: str
    workload: Workload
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
    effective_parameters: dict[str, ParameterValue] = Field(default_factory=dict)


class TrainingResult(CandidateIdentity):
    """Expose training and validation scores separately from final holdout results."""

    duration: float
    failure: FailureStage | None = None
    message: str | None = None
    training_metrics: dict[str, float | None] | None = None
    selection_metric: str | None = None
    folds: int | None = None
    scores: dict[str, ScoreSummary] = Field(default_factory=dict)
    combinations: tuple[GridCombination, ...] = ()
    best_parameters: dict[str, ParameterValue] = Field(default_factory=dict)
    effective_parameters: dict[str, ParameterValue] = Field(default_factory=dict)
    search_duration: float | None = None
    warnings: tuple[str, ...] = ()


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
    training_results: tuple[TrainingResult, ...]
    tested_at: datetime | None = None
    message: str | None = None
