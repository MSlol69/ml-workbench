import dataclasses

import numpy as np
import pandas as pd
from sklearn.pipeline import Pipeline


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
