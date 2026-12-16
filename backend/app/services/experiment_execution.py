"""Turn an accepted configuration into a trusted engine run on a local worker."""
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from importlib.metadata import version
from json import dumps
from pickle import Pickler
from platform import python_version
from uuid import UUID, uuid4

from pydantic import TypeAdapter

from backend.ml_engine.experiments.experiment import Experiment
from backend.ml_engine.experiments.experiment_runner import ExperimentRunner
from backend.ml_engine.experiments.experiment_result import FailureStage
from backend.ml_engine.models.model_config import ModelConfig
from backend.ml_engine.preprocessing.preprocessing_config import PreprocessingConfig
from common.logger import get_logger

from ..core.dataset_store import DatasetStore, StoredDataset
from ..core.execution_store import ExecutionRejection, ExecutionStore, StoredExecution
from ..core.limits import MAX_CONCURRENT_RUNS, MAX_PLOT_CATEGORIES, MAX_PLOT_POINTS
from ..schemas.execution import (
    CandidateIdentity, CandidateResult, ExecutionDetail, ExecutionRequest, ExecutionSnapshot, FeatureSchema,
    ResolvedModel,
)
from ..schemas.experiment_configuration import ConfigurationValidation, PreprocessingCandidate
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
    validation: ConfigurationValidation, submission: str,
) -> tuple[StoredExecution, ExperimentRunner]:
    """Freeze reproducibility metadata and build the independent runner."""
    config = request.configuration
    assert config.target is not None
    assert validation.train_rows is not None and validation.test_rows is not None
    features, _ = entry.dataset.get_features_target(config.target, config.excluded_columns)
    models = [ModelConfig(create_estimator(item.model_id, item.parameters), item.name) for item in config.models]
    preprocessing = [preprocessing_adapter.validate_python(
        {"name": item.name, **item.selected_options()},
    ) for item in config.preprocessing]
    runner = ExperimentRunner(Experiment(
        dataset=entry.dataset, target=config.target, excluded_columns=tuple(config.excluded_columns),
        test_size=config.split.test_size, random_state=config.split.seed, models=models,
        preprocessing_configs=preprocessing,
    ))
    runner.plot_limits = MAX_PLOT_POINTS, MAX_PLOT_CATEGORIES
    snapshot = ExecutionSnapshot(
        execution_id=request.execution_id, experiment_id=experiment_id, original_name=request.name,
        filename=entry.filename, configuration=config, dataset_rows=entry.row_count, dataset_columns=entry.column_count,
        original_size_bytes=entry.original_size_bytes, dataset_uploaded_at=entry.uploaded_at,
        created_at=datetime.now(UTC),
        features=tuple(FeatureSchema(name=str(name), dtype=str(dtype)) for name, dtype in features.dtypes.items()),
        resolved_models=tuple(ResolvedModel(candidate_id=item.id, parameters=model.model.get_params(deep=True))
                              for item, model in zip(config.models, models, strict=True)),
        train_rows=validation.train_rows, test_rows=validation.test_rows,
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
        snapshot.model_dump_json(), candidates,
    ), runner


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
    record, runner = _prepare(experiment_id, request, entry, validation, submission)
    # Dataset deletion takes the same lock as acceptance. Validation itself can stay off-lock.
    with store.lock:
        previous = store.existing(request.execution_id, experiment_id, submission)
        if previous is not None:
            return previous
        if datasets.get(entry.dataset_id) is not entry:
            raise ExecutionRejection(409, "Dataset availability changed. Refresh and validate the experiment again.")
        store.register(record)
        logger.info("execution_accepted id=%s experiment=%s combinations=%s",
                    record.execution_id, experiment_id, len(record.candidates))
        try:
            workers.submit(_execute, record, runner, store)
        except RuntimeError:
            store.finish(record.execution_id, "The training worker is unavailable. Try again.")
        return store.detail(record.execution_id)


def _execute(record: StoredExecution, runner: ExperimentRunner, store: ExecutionStore) -> None:
    """Publish actual candidate events and preserve completed work on unexpected failure."""
    execution_id = record.execution_id

    def started(index: int) -> None:
        """Publish the current stable candidate identity."""
        candidate = record.candidates[index]
        store.start_candidate(execution_id, candidate)
        logger.info("candidate_started execution=%s result=%s", execution_id, candidate.result_id)

    message = None
    try:
        for attempt in runner.iter_attempts(started):
            candidate = record.candidates[attempt.index]
            output = attempt.result
            failure = attempt.failure
            estimate = ArtifactCounter(store.max_bytes)
            if output is not None:
                try:
                    # Only server-constructed pipelines are measured. No bytes are kept or loaded.
                    Pickler(estimate, protocol=5).dump(output.pipeline)
                except MemoryError:
                    output, failure = None, "resource"
                except Exception:
                    output, failure = None, "internal"
            result = store.record_result(
                execution_id,
                CandidateResult(
                    **candidate.model_dump(), duration=attempt.duration, metrics=output.metrics if output else None,
                    plot=output.plot if output else None, failure=failure, message=FAILURES.get(failure) if failure else None,
                ),
                output.pipeline if output else None, estimate.size,
            )
            if result.failure:
                logger.warning("candidate_failed execution=%s result=%s stage=%s seconds=%.3f",
                               execution_id, result.result_id, result.failure, result.duration)
            else:
                logger.info("candidate_completed execution=%s result=%s seconds=%.3f",
                            execution_id, result.result_id, result.duration)
    except Exception as error:
        logger.error("execution_error id=%s type=%s", execution_id, type(error).__name__)
        message = "Training stopped before all candidates finished. Review available results and retry in an editable draft."
    finally:
        summary = store.finish(execution_id, message)
        logger.info("execution_finished id=%s status=%s seconds=%.3f successful=%s failed=%s",
                    execution_id, summary.status, summary.elapsed, summary.successful, summary.failed)
