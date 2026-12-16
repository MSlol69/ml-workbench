"""Own public configuration metadata and the allowlist of estimator factories."""

from collections.abc import Callable, Iterable, Iterator
from dataclasses import dataclass
from math import isfinite

from sklearn.base import BaseEstimator
from sklearn.ensemble import RandomForestClassifier, RandomForestRegressor
from sklearn.linear_model import LinearRegression, LogisticRegression
from sklearn.neighbors import KNeighborsClassifier, KNeighborsRegressor
from sklearn.svm import SVC, SVR
from sklearn.tree import DecisionTreeClassifier, DecisionTreeRegressor

from backend.ml_engine.datasets.validation import Task
from backend.ml_engine.preprocessing import options as engine_options

from ..core.limits import MAX_LOGISTIC_ITERATIONS
from ..schemas.experiment_configuration import (
    ConfigurationCatalog,
    ModelOption,
    ParameterOption,
    ParameterValue,
    PreprocessingControl,
    PreprocessingField,
    PreprocessingOption,
)


@dataclass(frozen=True)
class ModelDefinition:
    """Keep the serialized specification next to its trusted Python constructor.

    Attributes:
        option: Public task, labels and parameter rules.
        factory: Known scikit-learn class accepting the validated parameter keywords.
    """

    option: ModelOption
    factory: Callable[..., BaseEstimator]


def _model(
    factory: type[BaseEstimator], name: str, task: Task, description: str, *parameters: ParameterOption,
) -> ModelDefinition:
    """Register an estimator using its class name as the public identifier."""
    return ModelDefinition(ModelOption(
        id=factory.__name__, name=name, task=task, description=description, parameters=list(parameters),
    ), factory)


# The catalog defaults also initialize every trusted factory call. Split
# reproducibility in F-007 uses an independent seed.
REGULARIZATION = ParameterOption(
    id="C", name="C", type="number", default=1.0, minimum=0.0001, maximum=1000,
    description="Inverse regularization strength. Lower values constrain the fit more strongly.",
)
MODEL_SEED = ParameterOption(
    id="random_state", name="Model seed", type="integer", default=42, nullable=True,
    minimum=0, maximum=2**32 - 1,
    description="Fix estimator randomness independently of the train/test split. None leaves the estimator unseeded.",
)
NEIGHBORS = ParameterOption(
    id="n_neighbors", name="Neighbors", type="integer", default=5, minimum=1, maximum=100,
    description="Training neighbors per prediction. The training partition must contain at least this many samples.",
)
WEIGHTS = ParameterOption(
    id="weights", name="Neighbor weights", type="enum", default="uniform", choices=["uniform", "distance"],
    description="Use equal weights or give closer neighbors more influence.",
)
TREE_DEPTH = ParameterOption(
    id="max_depth", name="Maximum depth", type="integer", default=20, nullable=True, minimum=1, maximum=64,
    description="Limit each tree's depth. None permits growth up to the estimator's other stopping criteria.",
)
SPLIT_SIZE = ParameterOption(
    id="min_samples_split", name="Minimum split samples", type="integer", default=2, minimum=2, maximum=100,
    description="Require this many training samples before splitting a tree node.",
)
FOREST_SIZE = ParameterOption(
    id="n_estimators", name="Trees", type="integer", default=100, minimum=1, maximum=200,
    description="Number of trees to fit. More trees increase training time.",
)
KERNEL = ParameterOption(
    id="kernel", name="Kernel", type="enum", default="rbf", choices=["linear", "poly", "rbf", "sigmoid"],
    description="Similarity function used by the support vector model.",
)
GAMMA = ParameterOption(
    id="gamma", name="Gamma", type="enum", default="scale", choices=["scale", "auto"],
    description="Use data variance and feature count (scale) or feature count alone (auto). Linear kernels ignore gamma.",
)

MODELS = {
    definition.option.id: definition
    for definition in (
        _model(LogisticRegression, "Logistic regression", "classification",
               "Linear classifier for discrete labels. Scaling can help its optimizer.",
               REGULARIZATION, ParameterOption(
                   id="max_iter", name="Maximum iterations", type="integer",
                   default=500, minimum=1, maximum=MAX_LOGISTIC_ITERATIONS,
                   description="Upper limit on optimizer iterations.",
               ), MODEL_SEED),
        _model(KNeighborsClassifier, "K-nearest neighbors classifier", "classification",
               "Classifies from nearby training samples. Feature scales affect distances.", NEIGHBORS, WEIGHTS),
        _model(DecisionTreeClassifier, "Decision tree classifier", "classification",
               "Learns thresholds to separate classes.", TREE_DEPTH, SPLIT_SIZE, MODEL_SEED),
        _model(RandomForestClassifier, "Random forest classifier", "classification",
               "Combines predicted classes from randomized trees.", FOREST_SIZE, TREE_DEPTH, MODEL_SEED),
        _model(SVC, "Support vector classifier", "classification",
               "Fits a margin between classes. Nonlinear kernels may be slow on large datasets.",
               REGULARIZATION, KERNEL, GAMMA),
        _model(LinearRegression, "Linear regression", "regression",
               "Fits linear coefficients with ordinary least squares.", ParameterOption(
                   id="fit_intercept", name="Fit intercept", type="boolean", default=True,
                   description="Include a fitted intercept in predictions.",
               )),
        _model(KNeighborsRegressor, "K-nearest neighbors regressor", "regression",
               "Predicts from nearby training targets. Feature scales affect distances.", NEIGHBORS, WEIGHTS),
        _model(DecisionTreeRegressor, "Decision tree regressor", "regression",
               "Learns thresholds to predict real numerical targets.", TREE_DEPTH, SPLIT_SIZE, MODEL_SEED),
        _model(RandomForestRegressor, "Random forest regressor", "regression",
               "Averages numerical predictions from randomized trees.", FOREST_SIZE, TREE_DEPTH, MODEL_SEED),
        _model(SVR, "Support vector regressor", "regression",
               "Fits a support vector regression curve. Nonlinear kernels may be slow on large datasets.",
               REGULARIZATION, KERNEL, GAMMA),
    )
}

PREPROCESSING_LABELS: dict[str | None, tuple[str, str]] = {
    None: ("None", "Leave this step disabled."),
    "StandardScaler": ("Standard scaler", "Center and scale using the training mean and standard deviation."),
    "MinMaxScaler": ("Min-max scaler", "Scale using the training minimum and maximum."),
    "RobustScaler": ("Robust scaler", "Scale using the training median and interquartile range."),
    "mean": ("Mean", "Replace missing numerical values with the training mean."),
    "median": ("Median", "Replace missing numerical values with the training median."),
    "most_frequent": ("Most frequent", "Replace missing values with the most frequent training value."),
    "constant": (
        "Constant",
        "Fill missing categories with the fixed text Missing. "
        "With encoding, boolean and numeric categorical labels can become text and ordinal ordering can change.",
    ),
    "OneHotEncoder": ("One-hot encoder", "Create category indicator columns. Unseen categories produce all zeros."),
    "OrdinalEncoder": ("Ordinal encoder", "Assign an integer code per category. Unseen categories use −1."),
}


def _preprocessing(
    field: PreprocessingField, name: str, description: str, values: Iterable[str | None],
) -> PreprocessingControl:
    """Build control metadata from the actual registered engine option keys."""
    return PreprocessingControl(id=field, name=name, description=description, options=[
        PreprocessingOption(value=value, name=PREPROCESSING_LABELS[value][0],
                            description=PREPROCESSING_LABELS[value][1])
        for value in values
    ])


PREPROCESSING = [
    _preprocessing("numerical_scaler", "Numerical scaling", "Adjust feature scales from training statistics.",
                   engine_options.NUMERICAL_SCALER),
    _preprocessing("missing_numerical_values", "Numerical missing values", "Choose how to fill missing numbers.",
                   engine_options.MISSING_NUMERICAL_VALUES),
    _preprocessing("missing_categorical_values", "Categorical missing values", "Choose how to fill missing categories.",
                   engine_options.MISSING_CATEGORICAL_VALUES),
    _preprocessing("categorical_encoding", "Categorical encoding", "Convert categorical values to numerical features.",
                   engine_options.CATEGORICAL_ENCODING),
]
PREPROCESSING_VALUES = {control.id: {option.value for option in control.options} for control in PREPROCESSING}


def get_catalog() -> ConfigurationCatalog:
    """Expose documentation without including Python estimator factories."""
    return ConfigurationCatalog(models=[definition.option for definition in MODELS.values()], preprocessing=PREPROCESSING)


def _parameter_error(option: ParameterOption, value: ParameterValue) -> str | None:
    """Check a scalar against the editable type and bounds described by the catalog."""
    if value is None:
        return None if option.nullable else f"{option.name} requires a value."
    if option.type == "boolean":
        return None if isinstance(value, bool) else f"{option.name} must be true or false."
    if option.type == "enum":
        return None if value in option.choices else f"{option.name} must be one of: {', '.join(option.choices)}."
    if not isinstance(value, (int, float)) or isinstance(value, bool):
        return f"{option.name} requires a numeric value."
    if option.type == "integer" and not isinstance(value, int):
        return f"{option.name} requires an integer."
    if isinstance(value, float) and not isfinite(value):
        return f"{option.name} requires a finite value."
    if option.minimum is not None and value < option.minimum:
        return f"{option.name} must be at least {option.minimum:g}."
    if option.maximum is not None and value > option.maximum:
        return f"{option.name} must be at most {option.maximum:g}."
    return None


def parameter_issues(
    option: ModelOption, parameters: dict[str, ParameterValue],
) -> Iterator[tuple[str, str, str]]:
    """Yield the code, field and message for each unsupported parameter override.

    Args:
        option: The trusted estimator's public parameter definitions.
        parameters: Candidate overrides supplied by the caller.

    Yields:
        A machine code, parameter key and actionable message for each problem.
    """
    supported = {parameter.id: parameter for parameter in option.parameters}
    for name, value in parameters.items():
        parameter = supported.get(name)
        if parameter is None:
            yield "unknown_parameter", name, f"Remove the unsupported parameter {name!r}."
            continue
        message = _parameter_error(parameter, value)
        if message is not None:
            yield "invalid_parameter", name, message


def create_estimator(model_id: str, parameters: dict[str, ParameterValue]) -> BaseEstimator:
    """Construct an unfitted estimator using validated defaults and overrides.

    Args:
        model_id: Stable allowlisted estimator identifier.
        parameters: Candidate parameter overrides to validate before construction.

    Returns:
        A fresh instance of the registered scikit-learn estimator.

    Raises:
        ValueError: The model or supplied parameter values are unsupported.
    """
    definition = MODELS.get(model_id)
    if definition is None:
        raise ValueError("Select a model from the supported catalog.")
    problem = next(parameter_issues(definition.option, parameters), None)
    if problem is not None:
        raise ValueError(problem[2])
    defaults = {parameter.id: parameter.default for parameter in definition.option.parameters}
    return definition.factory(**(defaults | parameters))
