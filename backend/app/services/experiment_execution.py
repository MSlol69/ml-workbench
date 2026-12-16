"""Turn an accepted configuration into a trusted engine run on a local worker."""
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from hashlib import sha256
from importlib.metadata import version
from json import dumps
from pickle import Pickler
from platform import python_version
from time import perf_counter
from uuid import UUID, uuid4

import pandas as pd
from pydantic import TypeAdapter
from sklearn.pipeline import Pipeline

from backend.ml_engine.datasets.validation import Task, get_feature_types
from backend.ml_engine.experiments.experiment_result import CandidateFailure, FailureStage
from backend.ml_engine.experiments.holdout import holdout_rows
from backend.ml_engine.experiments.model_selection import (
    Fold, SearchFailure, build_candidate_pipeline, default_selection_metric, evaluate_candidate,
    fit_candidate, make_cv_splits,
)
from backend.ml_engine.models.model_config import ModelConfig
from backend.ml_engine.preprocessing.preprocessing_config import PreprocessingConfig
from common.logger import get_logger

from ..core.dataset_store import DatasetStore, StoredDataset
from ..core.execution_store import ExecutionRejection, ExecutionStore, StoredExecution
from ..core.limits import CV_WORKERS, MAX_CONCURRENT_RUNS, MAX_PLOT_CATEGORIES, MAX_PLOT_POINTS
from ..schemas.execution import (
    CandidateIdentity, CandidateResult, ExecutionDetail, ExecutionRequest, ExecutionSnapshot, FeatureSchema,
    ResolvedModel, TrainingResult,
)
from ..schemas.experiment_configuration import (
    ConfigurationValidation, ExperimentConfiguration, ModelCandidate, PreprocessingCandidate, Workload,
)
from .configuration_catalog import create_estimator
from .configuration_validation import validate_configuration

logger = get_logger(__name__)
preprocessing_adapter = TypeAdapter(PreprocessingConfig)
workers = ThreadPoolExecutor(max_workers=MAX_CONCURRENT_RUNS, thread_name_prefix="mlwb-training")
FAILURES: dict[FailureStage, str] = {
    "training": "The pipeline could not fit. Check feature types, missing values and preprocessing settings.",
    "prediction": "The fitted pipeline could not predict the test samples. Check preprocessing and model settings.",
    "evaluation": "Metrics could not be calculated reliably for this candidate.",
    "resource": "The candidate exceeded available resources. Try fewer samples or a smaller model.",
    "internal": "An unexpected candidate error occurred. Try a different configuration.",
}


class InvalidExecution(ValueError):
    """Expose the same structured validation issues as readiness preflight."""

    def __init__(self, validation: ConfigurationValidation) -> None:
        """Retain the blocking validation response."""
        super().__init__("The experiment configuration is not ready.")
        self.validation = validation


class ArtifactCounter:
    """Estimate a trusted artifact's serialized size without retaining serialized data."""

    def __init__(self, limit: int) -> None:
        """Set a byte budget for this size calculation."""
        self.size = 0
        self.limit = limit

    def write(self, data: bytes) -> int:
        """Count and discard bytes emitted by Pickler."""
        self.size += len(data)
        if self.size > self.limit:
            raise MemoryError("Artifact exceeds the local storage estimate limit.")
        return len(data)


def _prepare(
    experiment_id: UUID, request: ExecutionRequest, entry: StoredDataset,
    submission: str, workload: Workload,
) -> tuple[StoredExecution, list[int]]:
    """Freeze reproducibility metadata and the holdout's exact row positions."""
    config = request.configuration
    assert config.target is not None and config.task is not None
    features, target = entry.dataset.get_features_target(config.target, config.excluded_columns)
    train_positions, test_positions = holdout_rows(target, config.task, config.split.test_size, config.split.seed)
    snapshot = ExecutionSnapshot(
        execution_id=request.execution_id, experiment_id=experiment_id, original_name=request.name,
        filename=entry.filename, configuration=config, dataset_rows=entry.row_count, dataset_columns=entry.column_count,
        original_size_bytes=entry.original_size_bytes, dataset_uploaded_at=entry.uploaded_at,
        created_at=datetime.now(UTC),
        features=tuple(FeatureSchema(name=str(name), dtype=str(dtype)) for name, dtype in features.dtypes.items()),
        resolved_models=tuple(
            ResolvedModel(candidate_id=item.id, parameters=create_estimator(item.model_id, item.parameters).get_params())
            for item in config.models
        ),
        train_rows=len(train_positions), test_rows=len(test_positions),
        partition_digest=sha256(dumps(
            [str(entry.dataset_id), train_positions, test_positions], separators=(",", ":"),
        ).encode()).hexdigest(),
        workload=workload,
        versions={"python": python_version(), **{
            name: version(name) for name in ("pandas", "numpy", "scikit-learn", "scipy", "joblib")
        }},
    )
    steps: list[PreprocessingCandidate | None] = list(config.preprocessing) or [None]
    candidates = tuple(
        CandidateIdentity(
            result_id=uuid4(), model_id=model.id, model_name=model.name,
            preprocessing_id=step.id if step else None, preprocessing_name=step.name if step else "Raw input",
        )
        for model in config.models for step in steps
    )
    return StoredExecution(
        request.execution_id, experiment_id, entry.dataset_id, request.name, submission,
        snapshot.model_dump_json(), candidates, test_positions,
    ), train_positions


def submit(
    experiment_id: UUID, request: ExecutionRequest, datasets: DatasetStore, store: ExecutionStore,
) -> ExecutionDetail:
    """Validate a submission and dispatch at most one worker for its idempotency key.

    Args:
        experiment_id: Stable workspace identity.
        request: Submission with configuration and retry token.
        datasets: Shared process-local inputs.
        store: Lifecycle, capacity and artifact owner for the execution.

    Returns:
        The accepted execution or the existing record for an exact retry.

    Raises:
        InvalidExecution: The submitted configuration is not feasible.
        ExecutionRejection: A conflict, resource limit or concurrent deletion prevents acceptance.
    """
    submission = dumps(request.model_dump(mode='json'), sort_keys=True)
    previous = store.existing(request.execution_id, experiment_id, submission)
    if previous is not None:
        return previous
    dataset_id = request.configuration.dataset_id
    entry = datasets.get(dataset_id) if dataset_id is not None else None
    configuration = request.configuration.model_copy(update={"split": request.configuration.split})
    validation = validate_configuration(configuration, entry)
    if entry is None or not validation.ready:
        raise InvalidExecution(validation)
    record, train_positions = _prepare(experiment_id, request, entry, submission, validation.workload)
    # Dataset deletion takes the same lock as acceptance. Validation itself can stay off-lock.
    with store.lock:
        previous = store.existing(request.execution_id, experiment_id, submission)
        if previous is not None:
            return previous
        if datasets.get(entry.dataset_id) is not entry:
            raise ExecutionRejection(409, "Dataset availability changed. Refresh and validate the experiment again.")
        replaced = store.register(record)
        try:
            workers.submit(_train, record, request.configuration, entry, train_positions, store)
        except RuntimeError:
            store.cancel_training_dispatch(record, replaced)
            raise ExecutionRejection(503, "The training worker is unavailable. Try again.") from None
        if replaced is not None:
            store.retire_replaced(replaced)
        logger.info("execution_accepted id=%s experiment=%s combinations=%s",
                    record.execution_id, experiment_id, len(record.candidates))
        return store.detail(record.execution_id)


def _fit(
    candidate: CandidateIdentity, model: ModelCandidate, preprocessing: PreprocessingConfig,
    features: pd.DataFrame, target: pd.Series, columns: dict[str, list[str]],
    task: Task, cv: list[Fold] | None, metric: str | None, budget: int,
) -> tuple[TrainingResult, Pipeline | None, int]:
    """Translate a training attempt to safe metadata and measure the fitted artifact."""
    started = perf_counter()
    result = TrainingResult(
        **candidate.model_dump(), duration=0, selection_metric=metric, folds=len(cv) if cv else None,
    )
    estimate = ArtifactCounter(budget)
    failure: FailureStage
    try:
        configured = ModelConfig(create_estimator(model.model_id, model.parameters), model.name)
        pipeline = build_candidate_pipeline(configured, preprocessing, columns)
        fitted = fit_candidate(pipeline, features, target, task, cv, metric, model.search_space, workers=CV_WORKERS)
        result.training_metrics = fitted.training_metrics
        result.scores = fitted.scores
        result.combinations = fitted.combinations
        result.best_parameters = fitted.best_parameters
        result.search_duration = fitted.search_duration
        result.warnings = fitted.warnings
        # Measure only trusted pipelines and discard all emitted bytes.
        Pickler(estimate, protocol=5).dump(fitted.pipeline)
        result.effective_parameters = fitted.pipeline.named_steps["model"].get_params()
        result.duration = perf_counter() - started
        return result, fitted.pipeline, estimate.size
    except SearchFailure as error:
        failure = error.stage
        result.combinations = error.combinations
        result.search_duration = error.duration
    except CandidateFailure as error:
        failure = error.stage
    except MemoryError:
        failure = "resource"
    except Exception as error:
        failure = "internal"
        logger.error("candidate_training_error result=%s type=%s", candidate.result_id, type(error).__name__)
    result.duration = perf_counter() - started
    result.failure = failure
    result.message = FAILURES[failure]
    return result, None, 0


def _train(
    record: StoredExecution, config: ExperimentConfiguration, entry: StoredDataset,
    train_positions: list[int], store: ExecutionStore,
) -> None:
    """Train independent candidates with one shared set of training-only folds."""
    message = None
    execution_id = record.execution_id
    try:
        assert config.target is not None and config.task is not None
        features, target = entry.dataset.get_features_target(config.target, config.excluded_columns)
        features, target = features.iloc[train_positions], target.iloc[train_positions]
        columns = get_feature_types(features)
        settings = config.validation
        cv, metric = None, None
        if settings.strategy == "cv":
            cv = make_cv_splits(target, config.task, settings.folds, settings.shuffle, settings.seed)
            metric = settings.selection_metric or default_selection_metric(config.task)
        models = {item.id: item for item in config.models}
        steps = {item.id: preprocessing_adapter.validate_python(
            {"name": item.name, **item.selected_options()},
        ) for item in config.preprocessing}
        raw = PreprocessingConfig()
        for candidate in record.candidates:
            store.start_candidate(execution_id, candidate)
            logger.info("candidate_started execution=%s result=%s", execution_id, candidate.result_id)
            result, pipeline, estimate = _fit(
                candidate, models[candidate.model_id], raw if candidate.preprocessing_id is None else steps[candidate.preprocessing_id],
                features, target, columns, config.task, cv, metric, store.max_bytes,
            )
            result = store.record_training(execution_id, result, pipeline, estimate)
            if result.failure is not None:
                logger.warning("candidate_failed execution=%s result=%s stage=%s",
                               execution_id, result.result_id, result.failure)
    except Exception as error:
        logger.error("execution_training_error id=%s type=%s", execution_id, type(error).__name__)
        message = "Training stopped before all candidates finished. Review available results and retry if needed."
    finally:
        summary = store.finish_training(execution_id, message)
        logger.info("execution_training_finished id=%s status=%s successful=%s failed=%s",
                    execution_id, summary.status, summary.successful, summary.failed)


def submit_test(
    execution_id: UUID, config: ExperimentConfiguration, datasets: DatasetStore, store: ExecutionStore,
) -> ExecutionDetail:
    """Claim the test phase once and dispatch it while deletion remains guarded."""
    with store.lock:
        record = store.accept_test(execution_id, config)
        if record is not None:
            entry = datasets.get(record.dataset_id)
            if entry is None:
                store.cancel_test_dispatch(execution_id)
                raise ExecutionRejection(409, "The training dataset is no longer available.")
            try:
                workers.submit(_test, record, config, entry, store)
            except RuntimeError:
                store.cancel_test_dispatch(execution_id)
                raise ExecutionRejection(503, "The final test worker is unavailable. Try again.") from None
        return store.detail(execution_id)


def _test(
    record: StoredExecution, config: ExperimentConfiguration, entry: StoredDataset, store: ExecutionStore,
) -> None:
    """Evaluate the retained pipelines on the reserved holdout without fitting."""
    execution_id = record.execution_id
    message = None
    try:
        assert config.target is not None and config.task is not None
        features, target = entry.dataset.get_features_target(config.target, config.excluded_columns)
        features, target = features.iloc[record.test_positions], target.iloc[record.test_positions]
        for trained in record.training_results:
            pipeline = record.pipelines.get(trained.result_id)
            if pipeline is None:
                continue
            identity = CandidateIdentity.model_validate(trained.model_dump())
            store.start_candidate(execution_id, identity)
            started = perf_counter()
            result = CandidateResult(
                **identity.model_dump(), duration=0, effective_parameters=trained.effective_parameters,
            )
            try:
                result.metrics, result.plot = evaluate_candidate(
                    pipeline, features, target, config.task, (MAX_PLOT_POINTS, MAX_PLOT_CATEGORIES),
                )
            except CandidateFailure as error:
                result.failure = error.stage
            except MemoryError:
                result.failure = "resource"
            except Exception as error:
                result.failure = "internal"
                logger.error("candidate_test_error result=%s type=%s", trained.result_id, type(error).__name__)
            result.duration = perf_counter() - started
            result.message = FAILURES[result.failure] if result.failure else None
            store.record_test(execution_id, result)
    except Exception as error:
        logger.error("execution_test_error id=%s type=%s", execution_id, type(error).__name__)
        message = "Final testing stopped before all candidates finished."
    finally:
        store.finish_test(execution_id, message)
