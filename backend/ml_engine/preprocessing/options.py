from sklearn.impute import SimpleImputer
from sklearn.preprocessing import (
    StandardScaler,
    MinMaxScaler,
    RobustScaler,
    OneHotEncoder,
    OrdinalEncoder,
)

NUMERICAL_SCALER = {
    None: None,
    "StandardScaler": StandardScaler,
    "MinMaxScaler": MinMaxScaler,
    "RobustScaler": RobustScaler,
}
MISSING_NUMERICAL_VALUES = {
    None: None,
    "mean": lambda: SimpleImputer(strategy="mean",keep_empty_features=True),
    "median": lambda: SimpleImputer(strategy="median",keep_empty_features=True),
    "most_frequent": lambda: SimpleImputer(strategy="most_frequent", keep_empty_features=True),
}

MISSING_CATEGORICAL_VALUES = {
    None: None,
    "constant": lambda: SimpleImputer(strategy="constant", fill_value="Missing",keep_empty_features=True),
    "most_frequent": lambda: SimpleImputer(strategy="most_frequent", keep_empty_features=True),
}

CATEGORICAL_ENCODING = {
    None: None,
    "OneHotEncoder": lambda: OneHotEncoder(handle_unknown="ignore"),
    "OrdinalEncoder": lambda: OrdinalEncoder(handle_unknown="use_encoded_value", unknown_value=-1),
}

