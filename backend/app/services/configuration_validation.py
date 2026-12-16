"""Validate editable experiment snapshots without fitting or storing candidates."""

from collections.abc import Sequence
from dataclasses import dataclass
from math import prod
from typing import Literal

from backend.ml_engine.experiments.holdout import holdout_rows
from backend.ml_engine.experiments.model_selection import make_cv_splits, metric_names
from backend.ml_engine.datasets.validation import (
    DatasetValidationError,
    get_feature_types,
    require_observed_features,
    validate_target,
)

from ..core.dataset_store import StoredDataset
from ..core.limits import (
    EXPENSIVE_FIT_THRESHOLD, MAX_COMBINATIONS, MAX_CV_FOLDS, MAX_GRID_COMBINATIONS, MAX_PLANNED_FITS,
)
from ..schemas.experiment_configuration import (
    Candidate,
    ConfigurationValidation,
    ExperimentConfiguration,
    PreprocessingCandidate,
    PreprocessingField,
    ValidationIssue,
    Workload,
)
from .configuration_catalog import MODELS, PREPROCESSING_VALUES, parameter_issues


@dataclass(frozen=True)
class FeatureProfile:
    """Keep only the dtype and missingness facts needed for compatibility warnings.

    Attributes:
        numerical: Whether the dataset has numeric features.
        categorical: Whether it has categorical features.
        missing_numerical: Whether numeric features contain missing values.
        missing_categorical: Whether categorical features contain missing values.
    """

    numerical: bool
    categorical: bool
    missing_numerical: bool
    missing_categorical: bool
    train_rows: int | None
    test_rows: int | None
    smallest_fit: int | None


def _validate_data(
    config: ExperimentConfiguration, entry: StoredDataset | None, issues: list[ValidationIssue],
) -> FeatureProfile | None:
    """Validate labels for the holdout and inspect features on training rows."""
    if config.dataset_id is None:
        issues.append(ValidationIssue(
            section="data", code="dataset_required", message="Select an uploaded dataset.", field="dataset_id",
        ))
    elif entry is None:
        issues.append(ValidationIssue(
            section="data", code="dataset_unavailable", field="dataset_id",
            message="This dataset is no longer available. Upload the CSV again or select another dataset.",
        ))
    if config.target is None:
        issues.append(ValidationIssue(
            section="data", code="target_required", message="Select a target column.", field="target",
        ))
    elif entry is not None and config.target not in entry.columns:
        issues.append(ValidationIssue(
            section="data", code="target_unavailable", field="target",
            message="Select a target column that exists in this dataset.",
        ))
    if config.task is None:
        issues.append(ValidationIssue(
            section="data", code="task_required", message="Choose classification or regression.", field="task",
        ))
    if issues or entry is None or config.target is None or config.task is None:
        return None

    # Pass a real label after the required-field check. A missing draft target
    # must never cause the engine's standalone dataset-default fallback.
    try:
        features, target = entry.dataset.get_features_target(config.target, config.excluded_columns)
        validate_target(features, target, config.task)
    except DatasetValidationError as error:
        if error.code in {"no_features", "target_excluded", "unknown_exclusion", "no_feature_values", "unsupported_features"}:
            field = "dataset_id"
        else:
            field = "target"
        issues.append(ValidationIssue(section="data", code=error.code, message=str(error), field=field))
        return None
    if entry.row_count < 2:
        issues.append(ValidationIssue(
            section="data", code="insufficient_rows", field="dataset_id",
            message="A train/test split needs at least two samples. Upload a dataset with more samples.",
        ))
        return None

    train_rows = test_rows = smallest_fit = None
    # F-006 clients without split settings retain their configuration-only preflight.
    if "split" in config.model_fields_set or "validation" in config.model_fields_set:
        try:
            train, test = holdout_rows(target, config.task, config.split.test_size, config.split.seed)
            train_rows, test_rows = len(train), len(test)
            smallest_fit = train_rows
            features = features.iloc[train]
        except DatasetValidationError as error:
            issues.append(ValidationIssue(section="training", code=error.code, message=str(error), field="test_size"))
            return None
        settings = config.validation
        if settings.strategy == "cv" and settings.folds <= MAX_CV_FOLDS:
            try:
                splits = make_cv_splits(target.iloc[train], config.task, settings.folds, settings.shuffle, settings.seed)
                smallest_fit = min(len(fit) for fit, _ in splits)
            except ValueError as error:
                issues.append(ValidationIssue(
                    section="training", code="infeasible_cv", field="folds",
                    message=str(error),
                ))

    try:
        column_types = get_feature_types(features)
        require_observed_features(features)
    except DatasetValidationError as error:
        issues.append(ValidationIssue(section="data", code=error.code, message=str(error), field="dataset_id"))
        return None

    numerical = column_types["numerical"]
    categorical = column_types["categorical"]
    return FeatureProfile(
        train_rows=train_rows,
        test_rows=test_rows,
        smallest_fit=smallest_fit,
        numerical=bool(numerical),
        categorical=bool(categorical),
        missing_numerical=any(features[column].isna().any() for column in numerical),
        missing_categorical=any(features[column].isna().any() for column in categorical),
    )


def _validate_candidate_names(
    candidates: Sequence[Candidate], section: Literal["models", "preprocessing"], issues: list[ValidationIssue],
) -> None:
    """Check editable names and uniqueness of per-section validation keys."""
    seen: set[str] = set()
    model_names: set[str] = set()
    for candidate in candidates:
        if candidate.id in seen:
            issues.append(ValidationIssue(
                section=section, code="duplicate_candidate_id", candidate_id=candidate.id,
                message="Each configuration in this list needs its own identifier.",
            ))
        seen.add(candidate.id)
        name = candidate.name.strip().casefold()
        if not name:
            issues.append(ValidationIssue(
                section=section, code="name_required", candidate_id=candidate.id, field="name",
                message="Give this configuration a display name.",
            ))
        elif section == "models":
            if name in model_names:
                issues.append(ValidationIssue(
                    section=section, code="duplicate_candidate_name", candidate_id=candidate.id, field="name",
                    message="Choose a display name that is unique among model candidates.",
                ))
            model_names.add(name)


def _validate_models(
    config: ExperimentConfiguration, entry: StoredDataset | None, issues: list[ValidationIssue],
    profile: FeatureProfile | None,
) -> None:
    """Check candidate tasks and allowlisted parameters without constructing models."""
    if not config.models:
        issues.append(ValidationIssue(
            section="models", code="model_required", message="Add at least one model candidate.",
        ))
    _validate_candidate_names(config.models, "models", issues)
    for candidate in config.models:
        definition = MODELS.get(candidate.model_id)
        if definition is None:
            issues.append(ValidationIssue(
                section="models", code="unknown_model", field="model_id", candidate_id=candidate.id,
                message="Select a model from the supported catalog.",
            ))
            continue
        if config.task is not None and definition.option.task != config.task:
            issues.append(ValidationIssue(
                section="models", code="model_task_mismatch", field="model_id", candidate_id=candidate.id,
                message=f"{definition.option.name} supports {definition.option.task}. "
                        "Select a model for the current task or remove this candidate.",
            ))
        problems = list(parameter_issues(definition.option, candidate.parameters))
        for key, values in candidate.search_space.items():
            for value in values:
                problem = next(parameter_issues(definition.option, {key: value}), None)
                if problem is not None:
                    problems.append(problem)
                    break
        for code, field, message in problems:
            issues.append(ValidationIssue(
                section="models", code=code, candidate_id=candidate.id, field=field, message=message,
            ))
        if problems:
            continue
        neighbors = next(
            (candidate.parameters.get(parameter.id, parameter.default)
             for parameter in definition.option.parameters if parameter.id == "n_neighbors"), None,
        )
        neighbor_values = candidate.search_space.get("n_neighbors", [neighbors])
        fit_limit = profile.smallest_fit if profile else None
        if entry is not None and any(
            isinstance(value, int) and value > (fit_limit if fit_limit is not None else entry.row_count - 1)
            for value in neighbor_values
        ):
            issues.append(ValidationIssue(
                section="models", code="neighbors_exceed_training_rows", candidate_id=candidate.id,
                field="n_neighbors",
                message="Choose at most as many neighbors as there are samples in the smallest training partition.",
            ))


def _validate_preprocessing(
    config: ExperimentConfiguration, profile: FeatureProfile | None, issues: list[ValidationIssue],
) -> None:
    """Check registered rules and report data-dependent warnings without fitting."""
    _validate_candidate_names(config.preprocessing, "preprocessing", issues)
    candidates: Sequence[PreprocessingCandidate | None] = config.preprocessing or (None,)
    for candidate in candidates:
        selected = candidate.selected_options() if candidate is not None else {}
        candidate_id = candidate.id if candidate is not None else None
        unsupported = [field for field, value in selected.items() if value not in PREPROCESSING_VALUES[field]]
        for field in unsupported:
            issues.append(ValidationIssue(
                section="preprocessing", code="unknown_preprocessing_option", candidate_id=candidate_id, field=field,
                message="Choose a supported preprocessing option or disable this step.",
            ))
        if profile is not None and not unsupported:
            _preprocessing_warnings(selected, candidate_id, profile, issues)


def _preprocessing_warnings(
    selected: dict[PreprocessingField, str | None],
    candidate_id: str | None,
    profile: FeatureProfile,
    issues: list[ValidationIssue],
) -> None:
    """Distinguish ineffective preprocessing and possible fit-time incompatibilities."""
    for field in PREPROCESSING_VALUES:
        numerical = field in {"numerical_scaler", "missing_numerical_values"}
        present = profile.numerical if numerical else profile.categorical
        if selected.get(field) is not None and not present:
            dtype = "numerical" if numerical else "categorical"
            issues.append(ValidationIssue(
                severity="warning", section="preprocessing", code="no_matching_features",
                candidate_id=candidate_id, field=field,
                message=f"This option has no effect because there are no {dtype} features.",
            ))
    if profile.categorical and selected.get("categorical_encoding") is None:
        issues.append(ValidationIssue(
            severity="warning", section="preprocessing", code="raw_categorical_features",
            candidate_id=candidate_id, field="categorical_encoding",
            message="Unencoded categorical features may be incompatible with some estimators.",
        ))
    for field, missing in (
        ("missing_numerical_values", profile.missing_numerical),
        ("missing_categorical_values", profile.missing_categorical),
    ):
        if missing and selected.get(field) is None:
            issues.append(ValidationIssue(
                severity="warning", section="preprocessing", code="unhandled_missing_features",
                candidate_id=candidate_id, field=field,
                message="This feature group contains missing values. Some estimators may fail without imputation.",
            ))


def _validate_workload(config: ExperimentConfiguration, issues: list[ValidationIssue]) -> Workload:
    """Count all planned fits and enforce the local selection budget."""
    settings = config.validation
    cv = settings.strategy == "cv"
    steps = max(1, len(config.preprocessing))
    pipelines = len(config.models) * steps
    grid_sizes = [
        prod(len(values) for values in model.search_space.values())
        for model in config.models if model.search_space
    ]
    grid_combinations = steps * sum(grid_sizes)
    cv_fits = settings.folds * (grid_combinations + steps * (len(config.models) - len(grid_sizes))) if cv else 0
    total_fits = cv_fits + pipelines
    if pipelines > MAX_COMBINATIONS:
        issues.append(ValidationIssue(
            section="training", code="combination_limit",
            message=f"Reduce the number of candidate combinations to {MAX_COMBINATIONS} or fewer.",
        ))
    if cv and settings.folds > MAX_CV_FOLDS:
        issues.append(ValidationIssue(
            section="training", code="cv_fold_limit", field="folds",
            message=f"Choose at most {MAX_CV_FOLDS} folds.",
        ))
    if settings.selection_metric is not None and (
        not cv or (config.task is not None and settings.selection_metric not in metric_names(config.task))
    ):
        issues.append(ValidationIssue(
            section="training", code="invalid_selection_metric", field="selection_metric",
            message="Select a cross-validation metric supported by the current task.",
        ))
    if grid_sizes and not cv:
        issues.append(ValidationIssue(
            section="training", code="grid_requires_cv", field="strategy",
            message="Enable cross-validation to search a parameter grid.",
        ))
    if max(grid_sizes, default=0) > MAX_GRID_COMBINATIONS:
        issues.append(ValidationIssue(
            section="training", code="grid_combination_limit",
            message=f"Reduce each candidate grid to {MAX_GRID_COMBINATIONS} combinations or fewer.",
        ))
    if total_fits > MAX_PLANNED_FITS:
        issues.append(ValidationIssue(
            section="training", code="planned_fit_limit",
            message=f"Reduce the workload to {MAX_PLANNED_FITS} fits or fewer.",
        ))
    elif total_fits >= EXPENSIVE_FIT_THRESHOLD:
        issues.append(ValidationIssue(
            severity="warning", section="training", code="expensive_workload",
            message=f"This configuration plans {total_fits:,} fits and may take a long time.",
        ))
    return Workload(
        pipelines=pipelines, grid_combinations=grid_combinations, cv_fits=cv_fits,
        final_refits=pipelines, total_fits=total_fits, max_fits=MAX_PLANNED_FITS,
    )


def validate_configuration(
    config: ExperimentConfiguration, entry: StoredDataset | None,
) -> ConfigurationValidation:
    """Check one independent draft against immutable feature data and catalog rules.

    Args:
        config: Structurally validated request snapshot.
        entry: Resident dataset, if the submitted reference is still available.

    Returns:
        The configuration's readiness and actionable validation issues.
    """
    issues: list[ValidationIssue] = []
    profile = _validate_data(config, entry, issues)
    _validate_preprocessing(config, profile, issues)
    _validate_models(config, entry, issues, profile)
    workload = _validate_workload(config, issues)
    return ConfigurationValidation(
        ready=all(issue.severity != "error" for issue in issues), issues=issues,
        train_rows=profile.train_rows if profile else None, test_rows=profile.test_rows if profile else None,
        combinations=workload.pipelines, workload=workload,
    )
