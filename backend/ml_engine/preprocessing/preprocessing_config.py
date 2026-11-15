from dataclasses import dataclass
from typing import Literal
from .options import NUMERICAL_SCALER, MISSING_NUMERICAL_VALUES, MISSING_CATEGORICAL_VALUES, CATEGORICAL_ENCODING

NUMERICAL_SCALER = NUMERICAL_SCALER.keys()
MISSING_NUMERICAL_VALUES = MISSING_NUMERICAL_VALUES.keys()
MISSING_CATEGORICAL_VALUES = MISSING_CATEGORICAL_VALUES.keys()
CATEGORICAL_ENCODING = CATEGORICAL_ENCODING.keys()

@dataclass(frozen=True)
class PreprocessingConfig:
    name: str = ""
    numerical_scaler: Literal[*NUMERICAL_SCALER] = None
    missing_numerical_values: Literal[*MISSING_NUMERICAL_VALUES] = None
    missing_categorical_values: Literal[*MISSING_CATEGORICAL_VALUES] = None
    categorical_encoding: Literal[*CATEGORICAL_ENCODING]= None

    def __post_init__(self):
        if self.numerical_scaler not in NUMERICAL_SCALER:
            raise ValueError(f"Unknown value for numerical_scaler {self.numerical_scaler}")
        if self.missing_numerical_values not in MISSING_NUMERICAL_VALUES:
            raise ValueError(f"Unknown value for missing_numerical_values {self.missing_numerical_values}")
        if self.missing_categorical_values not in MISSING_CATEGORICAL_VALUES:
            raise ValueError(f"Unknown value for missing_categorical_values {self.missing_categorical_values}")
        if self.categorical_encoding not in CATEGORICAL_ENCODING:
            raise ValueError(f"Unknown value for categorical_encoding {self.categorical_encoding}")