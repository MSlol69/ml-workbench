import dataclasses

import numpy as np
import pandas as pd
from sklearn.pipeline import Pipeline


@dataclasses.dataclass
class ExperimentResult:
    model_name: str
    preprocessing_name: str
    pipeline: Pipeline
    metrics: dict[str, float]
