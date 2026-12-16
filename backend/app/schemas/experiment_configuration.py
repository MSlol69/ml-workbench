"""Describe the public configuration catalog, draft input and validation result."""

from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from backend.ml_engine.datasets.validation import Task

from ..services.dataset_upload import MAX_HEADER_CHARS

from ..core.limits import (
    MAX_COLUMNS, MAX_CV_FOLDS, MAX_GRID_COMBINATIONS, MAX_MODELS, MAX_PLANNED_FITS,
    MAX_PREPROCESSING, MAX_SEARCH_VALUES,
)
MAX_PARAMETERS = 16
ParameterType = Literal["integer", "number", "boolean", "enum"]
ParameterValue = int | float | bool | Annotated[str, Field(max_length=64)] | None
ParameterKey = Annotated[str, Field(min_length=1, max_length=64)]
OptionId = Annotated[str, Field(max_length=64)]
PreprocessingField = Literal[
    "numerical_scaler", "missing_numerical_values", "missing_categorical_values", "categorical_encoding",
]


class ParameterOption(BaseModel):
    """Describe one model parameter and the values accepted by its control.

    Attributes:
        id: Trusted scikit-learn parameter name.
        name: Human-readable control label.
        description: Short explanation of the parameter.
        type: Input kind used for validation and browser control selection.
        default: Backend value used when a candidate omits the parameter.
        nullable: Whether selecting explicit null is supported.
        minimum: Inclusive numeric lower bound, when applicable.
        maximum: Inclusive numeric upper bound, when applicable.
        choices: Available string values for an enum parameter.
    """

    id: str
    name: str
    description: str
    type: ParameterType
    default: ParameterValue
    nullable: bool = False
    minimum: float | None = None
    maximum: float | None = None
    choices: list[str] = Field(default_factory=list)


class ModelOption(BaseModel):
    """Describe an allowlisted estimator and its editable settings.

    Attributes:
        id: Stable public estimator identifier.
        name: Human-readable estimator name.
        description: Short purpose and relevant limitations.
        task: Supported supervised learning task.
        parameters: Available hyperparameter controls.
    """

    id: str
    name: str
    description: str
    task: Task
    parameters: list[ParameterOption]


class PreprocessingOption(BaseModel):
    """Describe a supported engine option, using null to disable its step.

    Attributes:
        value: Exact engine option value, or None for a disabled step.
        name: Human-readable option label.
        description: Behavior and relevant limitations.
    """

    value: str | None
    name: str
    description: str


class PreprocessingControl(BaseModel):
    """Describe an editable preprocessing field and its allowed options.

    Attributes:
        id: Stable field identifier used by experiment drafts.
        name: Human-readable field label.
        description: Purpose of this step.
        options: Available selections including the disabled option.
    """

    id: PreprocessingField
    name: str
    description: str
    options: list[PreprocessingOption]


class ConfigurationLimits(BaseModel):
    """Give the browser the same count limits enforced by the request schema.

    Attributes:
        models: Maximum model candidates per draft.
        preprocessing: Maximum explicit preprocessing candidates per draft.
    """

    models: int = MAX_MODELS
    preprocessing: int = MAX_PREPROCESSING
    cv_folds: int = MAX_CV_FOLDS
    search_values: int = MAX_SEARCH_VALUES
    grid_combinations: int = MAX_GRID_COMBINATIONS
    planned_fits: int = MAX_PLANNED_FITS


class ConfigurationCatalog(BaseModel):
    """Return the configuration controls supported by this server.

    Attributes:
        models: Allowlisted model definitions with tunable parameters.
        preprocessing: Engine-backed control definitions.
        limits: Per-draft configuration limits.
    """

    models: list[ModelOption]
    preprocessing: list[PreprocessingControl]
    limits: ConfigurationLimits = Field(default_factory=ConfigurationLimits)


class Candidate(BaseModel):
    """Identify a draft entry independently of its display name and order.

    Attributes:
        id: Browser-owned stable key for associating validation issues.
        name: User-editable display name.
    """

    model_config = ConfigDict(extra="forbid", strict=True)
    id: str = Field(min_length=1, max_length=64, pattern=r"^[a-zA-Z0-9_-]+$")
    name: str = Field(max_length=120)


class ModelCandidate(Candidate):
    """Represent one estimator selection and explicitly overridden parameters.

    Attributes:
        model_id: Stable estimator identifier from the catalog.
        parameters: Bounded scalar values keyed by supported parameter ID.
    """

    model_id: OptionId
    parameters: dict[ParameterKey, ParameterValue] = Field(default_factory=dict, max_length=MAX_PARAMETERS)
    search_space: dict[
        ParameterKey, Annotated[list[ParameterValue], Field(min_length=1, max_length=MAX_SEARCH_VALUES)]
    ] = Field(default_factory=dict, max_length=MAX_PARAMETERS)


class PreprocessingCandidate(Candidate):
    """Represent independent choices for the four supported processing steps.

    Attributes:
        numerical_scaler: Optional numeric scaling strategy.
        missing_numerical_values: Optional numeric imputation strategy.
        missing_categorical_values: Optional categorical imputation strategy.
        categorical_encoding: Optional categorical encoding strategy.
    """

    numerical_scaler: OptionId | None = None
    missing_numerical_values: OptionId | None = None
    missing_categorical_values: OptionId | None = None
    categorical_encoding: OptionId | None = None

    def selected_options(self) -> dict[PreprocessingField, str | None]:
        """Return the four editable fields without browser identity metadata."""
        return {
            "numerical_scaler": self.numerical_scaler,
            "missing_numerical_values": self.missing_numerical_values,
            "missing_categorical_values": self.missing_categorical_values,
            "categorical_encoding": self.categorical_encoding,
        }


class SplitSettings(BaseModel):
    """Use one explicit holdout contract for validation, EDA and execution."""

    model_config = ConfigDict(extra="forbid")
    test_size: float = Field(default=0.2, strict=True, gt=0, lt=1)
    seed: int = Field(default=42, strict=True, ge=0, le=2**32 - 1)


class ValidationSettings(BaseModel):
    """Choose holdout-only training or seeded model selection within the training partition."""

    model_config = ConfigDict(extra="forbid", strict=True)
    strategy: Literal["holdout", "cv"] = "holdout"
    folds: int = Field(default=5, ge=2)
    shuffle: bool = True
    seed: int = Field(default=42, ge=0, le=2**32 - 1)
    selection_metric: OptionId | None = None


class ExperimentConfiguration(BaseModel):
    """Accept an editable snapshot whose incomplete selections can be validated.

    Attributes:
        dataset_id: Reference to a resident dataset.
        target: Explicit experiment target, independent of the dataset default.
        task: Explicit classification or regression selection.
        preprocessing: Optional candidate list; empty means raw feature input.
        models: Candidate estimators submitted for validation.
    """

    model_config = ConfigDict(extra="forbid")
    dataset_id: UUID | None = None
    target: Annotated[str, Field(strict=True, max_length=MAX_HEADER_CHARS)] | None = None
    task: Task | None = None
    excluded_columns: list[Annotated[str, Field(strict=True, max_length=MAX_HEADER_CHARS)]] = Field(
        default_factory=list, max_length=MAX_COLUMNS,
    )
    split: SplitSettings = Field(default_factory=SplitSettings)
    validation: ValidationSettings = Field(default_factory=ValidationSettings)
    preprocessing: list[PreprocessingCandidate] = Field(default_factory=list, max_length=MAX_PREPROCESSING)
    models: list[ModelCandidate] = Field(default_factory=list, max_length=MAX_MODELS)


class ValidationIssue(BaseModel):
    """Locate a blocking error or nonblocking warning in the submitted draft.

    Attributes:
        severity: Whether the issue blocks readiness.
        section: Draft tab that can address the issue.
        code: Stable machine-readable issue identifier.
        message: Actionable user-facing explanation.
        candidate_id: Candidate key, if about a particular configuration.
        field: Affected field or hyperparameter, if applicable.
    """

    severity: Literal["error", "warning"] = "error"
    section: Literal["data", "preprocessing", "models", "training"]
    code: str
    message: str
    candidate_id: str | None = None
    field: str | None = None


class Workload(BaseModel):
    """Count potential fits before accepting a training request."""

    pipelines: int
    grid_combinations: int
    cv_fits: int
    final_refits: int
    total_fits: int
    max_fits: int


class ConfigurationValidation(BaseModel):
    """Return readiness and the issues that informed it.

    Attributes:
        ready: True when the submitted configuration has no known blocking issue.
        issues: Blocking errors and nonblocking warnings for this snapshot.
    """

    ready: bool
    issues: list[ValidationIssue]
    train_rows: int | None = None
    test_rows: int | None = None
    combinations: int = 0
    workload: Workload
