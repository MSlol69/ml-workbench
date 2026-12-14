import dataclasses

import numpy as np
import pandas as pd
from sklearn.pipeline import Pipeline


@dataclasses.dataclass
class ExperimentResult:
    """Store the fitted pipeline and holdout metrics for a successful combination.

    Attributes:
        model_name: Candidate model's display name.
        preprocessing_name: Display name of the preprocessing configuration.
        pipeline: Fitted preprocessing and estimator pipeline.
        metrics: Scores computed from held-out predictions.
    """
    model_name: str
    preprocessing_name: str
    pipeline: Pipeline
    metrics: dict[str, float]
