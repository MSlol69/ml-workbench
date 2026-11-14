from dataclasses import dataclass
from typing import Literal

@dataclass(frozen=True)
class PreprocessingConfig:
    name: str = ""
    numerical_scaler: Literal["StandardScaler", "MinMaxScaler", "RobustScaler", None] = None
    missing_numerical_values: Literal["mean", "median", "most frequent", None] = None
    missing_categorical_values: Literal["constant", "most frequent", None] = None
    categorical_encoding: Literal["OneHotEncoder", "OrdinalEncoder", None]= None

    def __post_init__(self):
        if self.numerical_scaler not in ["StandardScaler", "MinMaxScaler", "RobustScaler", None]:
            raise ValueError(f"Unknown value for numerical_scaler {self.numerical_scaler}")
        if self.missing_numerical_values not in ["mean", "median", "most frequent", None]:
            raise ValueError(f"Unknown value for missing_numerical_values {self.missing_numerical_values}")
        if self.missing_categorical_values not in ["constant", "most frequent", None]:
            raise ValueError(f"Unknown value for missing_categorical_values {self.missing_categorical_values}")
        if self.categorical_encoding not in ["OneHotEncoder", "OrdinalEncoder", None]:
            raise ValueError(f"Unknown value for categorical_encoding {self.categorical_encoding}")