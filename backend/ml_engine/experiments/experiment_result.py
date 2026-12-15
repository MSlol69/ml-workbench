import dataclasses

from typing import Literal
from sklearn.pipeline import Pipeline

from backend.ml_engine.evaluation.visualization import EvaluationPlot


@dataclasses.dataclass
class ExperimentResult:
    """Store the fitted pipeline and holdout metrics for a successful combination.

    Attributes:
        model_name: Candidate model's display name, if supplied.
        preprocessing_name: Display name of the preprocessing configuration.
        pipeline: Fitted preprocessing and estimator pipeline.
        metrics: Finite holdout scores, with None for unavailable R-squared.
    """
    model_name: str | None
    preprocessing_name: str
    pipeline: Pipeline
    metrics: dict[str, float | None]
    plot: EvaluationPlot | None = None


FailureStage = Literal["training", "prediction", "evaluation", "resource", "internal"]


@dataclasses.dataclass(frozen=True)
class CandidateAttempt:
    """Capture a timed candidate outcome in model/preprocessing iteration order."""

    index: int
    duration: float
    result: ExperimentResult | None
    failure: FailureStage | None = None


class CandidateFailure(RuntimeError):
    """Mark a candidate's failed stage without including input or exception text."""

    def __init__(self, stage: FailureStage) -> None:
        """Store only the known stage."""
        super().__init__(stage)
        self.stage = stage
