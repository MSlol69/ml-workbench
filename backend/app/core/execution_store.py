"""Own process-local execution state, artifact references and lifecycle transitions."""
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime
from json import dumps
from threading import RLock
from time import perf_counter
from uuid import UUID

from sklearn.pipeline import Pipeline

from common.logger import get_logger

from ..schemas.execution import (
    CandidateIdentity, CandidateResult, ExecutionDetail, ExecutionSnapshot, ExecutionStatus, ExecutionSummary,
    TrainingResult,
)
from ..schemas.experiment_configuration import ExperimentConfiguration
from .limits import MAX_ARTIFACT_BYTES, MAX_CONCURRENT_RUNS, MAX_EXECUTIONS, MAX_RESULTS

logger = get_logger(__name__)
ACTIVE_STATUSES = {"running", "testing"}


class ExecutionRejection(RuntimeError):
    """Report a safe resource, lifecycle or missing-record error."""

    def __init__(self, status: int, message: str) -> None:
        """Store the HTTP-facing status and actionable explanation."""
        super().__init__(message)
        self.status = status


@dataclass
class StoredExecution:
    """Retain immutable serialized configuration and mutable progress under the store lock."""

    execution_id: UUID
    experiment_id: UUID
    dataset_id: UUID
    name: str
    submission: str
    snapshot_json: str
    candidates: tuple[CandidateIdentity, ...]
    test_positions: list[int]
    status: ExecutionStatus = "running"
    current: CandidateIdentity | None = None
    training_results: list[TrainingResult] = field(default_factory=list)
    results: list[CandidateResult] = field(default_factory=list)
    pipelines: dict[UUID, Pipeline] = field(default_factory=dict)
    artifact_bytes: int = 0
    started: float = field(default_factory=perf_counter)
    ended: float | None = None
    test_started: float | None = None
    test_ended: float | None = None
    tested_at: datetime | None = None
    message: str | None = None

    def summary(self) -> ExecutionSummary:
        """Copy progress for serialization without exposing mutable storage."""
        testing = self.status in {"testing", "completed"}
        outcomes = self.results if testing else self.training_results
        successful = sum(result.failure is None for result in outcomes)
        now = perf_counter()
        elapsed = (self.ended if self.ended is not None else now) - self.started
        if self.test_started is not None:
            elapsed += (self.test_ended if self.test_ended is not None else now) - self.test_started
        return ExecutionSummary(
            execution_id=self.execution_id, experiment_id=self.experiment_id,
            dataset_id=self.dataset_id, name=self.name, status=self.status,
            total=len(self.pipelines) if testing else len(self.candidates),
            completed=len(outcomes), successful=successful, failed=len(outcomes) - successful,
            current=self.current, elapsed=elapsed,
        )


class ExecutionStore:
    """Serialize lifecycle mutations and reserve room for each accepted candidate set."""

    def __init__(
        self, max_concurrent: int = MAX_CONCURRENT_RUNS, max_runs: int = MAX_EXECUTIONS,
        max_results: int = MAX_RESULTS, max_bytes: int = MAX_ARTIFACT_BYTES,
    ) -> None:
        """Create an independent bounded store."""
        self.lock = RLock()
        self._runs: dict[UUID, StoredExecution] = {}
        self._latest: dict[UUID, UUID] = {}
        self._retired: dict[UUID, None] = {}
        self._max_retired = max(1, max_runs * 4)
        self.max_concurrent = max_concurrent
        self.max_runs = max_runs
        self.max_results = max_results
        self.max_bytes = max_bytes

    def _require(self, execution_id: UUID) -> StoredExecution:
        """Resolve a live identifier while the caller owns the lock."""
        record = self._runs.get(execution_id)
        if record is None:
            raise ExecutionRejection(404, "This execution is unavailable. It may have been deleted or the API restarted.")
        return record

    def existing(self, execution_id: UUID, experiment_id: UUID, submission: str) -> ExecutionDetail | None:
        """Return the original execution for an exact retry or reject token reuse."""
        with self.lock:
            record = self._runs.get(execution_id)
            if record is None:
                if execution_id in self._retired:
                    raise ExecutionRejection(409, "This submission was superseded by a newer training run.")
                return None
            if record.experiment_id != experiment_id or record.submission != submission:
                raise ExecutionRejection(409, "This execution ID already belongs to a different submission.")
            return self.detail(execution_id)

    def register(self, record: StoredExecution) -> StoredExecution | None:
        """Reserve execution and candidate capacity before dispatch."""
        with self.lock:
            current_id = self._latest.get(record.experiment_id)
            replaced = self._runs[current_id] if current_id is not None else None
            if replaced is not None and replaced.status not in {"trained", "failed"}:
                raise ExecutionRejection(409, "This experiment is locked. Duplicate it to change training settings.")
            self._check_name(record.experiment_id, record.name)
            if sum(item.status in ACTIVE_STATUSES for item in self._runs.values()) >= self.max_concurrent:
                raise ExecutionRejection(429, "Training capacity is busy. Wait for a running execution to finish.")
            retained = [item for item in self._runs.values() if item is not replaced]
            reserved = sum(len(item.candidates) for item in retained)
            if len(retained) >= self.max_runs or reserved + len(record.candidates) > self.max_results:
                raise ExecutionRejection(409, "Execution storage is full. Delete an experiment to release results.")
            if sum(item.artifact_bytes for item in retained) >= self.max_bytes:
                raise ExecutionRejection(409, "Artifact storage is full. Delete an experiment to release pipelines.")
            if replaced is not None:
                del self._runs[replaced.execution_id]
            self._runs[record.execution_id] = record
            self._latest[record.experiment_id] = record.execution_id
            return replaced

    def retire_replaced(self, replaced: StoredExecution) -> None:
        """Remember a superseded token without retaining its results or fitted pipelines."""
        with self.lock:
            self._retired[replaced.execution_id] = None
            if len(self._retired) > self._max_retired:
                del self._retired[next(iter(self._retired))]

    def cancel_training_dispatch(self, record: StoredExecution, replaced: StoredExecution | None) -> None:
        """Restore the previous run when worker dispatch fails before acceptance."""
        with self.lock:
            del self._runs[record.execution_id]
            if replaced is None:
                del self._latest[record.experiment_id]
            else:
                self._runs[replaced.execution_id] = replaced
                self._latest[record.experiment_id] = replaced.execution_id

    def detail(self, execution_id: UUID) -> ExecutionDetail:
        """Return a consistent progress and result snapshot."""
        with self.lock:
            item = self._require(execution_id)
            return ExecutionDetail(
                **item.summary().model_dump(), snapshot=ExecutionSnapshot.model_validate_json(item.snapshot_json),
                results=tuple(item.results), training_results=tuple(item.training_results), message=item.message,
                tested_at=item.tested_at,
            )

    def list(self) -> list[ExecutionSummary]:
        """Recover the latest run for each known experiment after browser reload."""
        with self.lock:
            return [self._runs[execution_id].summary() for execution_id in self._latest.values()]

    def _check_name(self, experiment_id: UUID, name: str) -> None:
        """Reject name collisions across accepted executions."""
        if any(eid != experiment_id and self._runs[rid].name.casefold() == name.casefold()
               for eid, rid in self._latest.items()):
            raise ExecutionRejection(409, "An experiment already uses this name. Choose a different name.")

    def rename(self, experiment_id: UUID, name: str) -> None:
        """Rename all runs belonging to an experiment without changing its snapshots."""
        with self.lock:
            if experiment_id not in self._latest:
                raise ExecutionRejection(404, "This experiment no longer has a stored execution.")
            self._check_name(experiment_id, name)
            for record in self._runs.values():
                if record.experiment_id == experiment_id:
                    record.name = name

    def start_candidate(self, execution_id: UUID, candidate: CandidateIdentity) -> None:
        """Publish the currently running candidate."""
        with self.lock:
            self._require(execution_id).current = candidate

    def record_training(
        self, execution_id: UUID, result: TrainingResult, pipeline: Pipeline | None, estimate: int,
    ) -> TrainingResult:
        """Commit a training outcome and its fitted pipeline under the artifact budget."""
        with self.lock:
            record = self._require(execution_id)
            if pipeline is not None:
                if sum(item.artifact_bytes for item in self._runs.values()) + estimate <= self.max_bytes:
                    record.pipelines[result.result_id] = pipeline
                    record.artifact_bytes += estimate
                else:
                    result = result.model_copy(update={
                        "training_metrics": None, "effective_parameters": {}, "failure": "resource",
                        "message": "Artifact storage is full. Free stored pipelines or increase the artifact limit.",
                    })
            record.training_results.append(result)
            record.current = None
            return result

    def finish_training(self, execution_id: UUID, message: str | None = None) -> ExecutionSummary:
        """Publish the editable training outcome and retain any successful fits."""
        with self.lock:
            record = self._require(execution_id)
            record.current = None
            record.status = "trained" if record.pipelines else "failed"
            record.ended = perf_counter()
            record.message = message if message else (
                None if record.pipelines else "All candidates failed. Review their failures and adjust the configuration."
            )
            return record.summary()

    def accept_test(self, execution_id: UUID, configuration: ExperimentConfiguration) -> StoredExecution | None:
        """Validate and atomically lock the latest matching execution for testing."""
        with self.lock:
            record = self._require(execution_id)
            snapshot = ExecutionSnapshot.model_validate_json(record.snapshot_json)
            if self._latest.get(record.experiment_id) != execution_id or dumps(
                configuration.model_dump(mode="json"), sort_keys=True,
            ) != dumps(snapshot.configuration.model_dump(mode="json"), sort_keys=True):
                raise ExecutionRejection(409, "The current configuration does not match the latest trained execution.")
            if record.status in {"testing", "completed"}:
                return None
            if record.status != "trained":
                raise ExecutionRejection(409, "Wait for a successful training run before testing.")
            if sum(item.status in ACTIVE_STATUSES for item in self._runs.values()) >= self.max_concurrent:
                raise ExecutionRejection(429, "Execution capacity is busy. Wait for an active execution to finish.")
            record.status = "testing"
            record.test_started = perf_counter()
            return record

    def cancel_test_dispatch(self, execution_id: UUID) -> None:
        """Release the lock when no final test worker could be dispatched."""
        with self.lock:
            record = self._require(execution_id)
            record.status = "trained"
            record.test_started = None

    def record_test(self, execution_id: UUID, result: CandidateResult) -> None:
        """Publish one final test attempt against the already fitted candidate."""
        with self.lock:
            record = self._require(execution_id)
            record.results.append(result)
            record.current = None

    def finish_test(self, execution_id: UUID, message: str | None = None) -> ExecutionSummary:
        """Keep the experiment locked after an accepted final evaluation."""
        with self.lock:
            record = self._require(execution_id)
            record.current = None
            record.status = "completed"
            record.test_ended = perf_counter()
            record.tested_at = datetime.now(UTC)
            record.message = message if message else (
                None if any(result.failure is None for result in record.results)
                else "All final test attempts failed. Review the candidate failures."
            )
            return record.summary()

    def pipeline(self, execution_id: UUID, result_id: UUID) -> Pipeline:
        """Resolve a fitted pipeline by its scoped identity."""
        with self.lock:
            fitted = self._require(execution_id).pipelines.get(result_id)
            if fitted is None:
                raise ExecutionRejection(404, "This result has no available fitted pipeline.")
            return fitted

    def export_source(
        self, execution_id: UUID, result_id: UUID,
    ) -> tuple[Pipeline, ExecutionSnapshot, CandidateResult, datetime, TrainingResult]:
        """Capture a fitted reference and its historical metadata before deletion can intervene."""
        with self.lock:
            fitted = self.pipeline(execution_id, result_id)
            item = self._require(execution_id)
            result = next(
                (result for result in item.results if result.result_id == result_id and result.failure is None), None,
            )
            if item.status != "completed" or result is None:
                raise ExecutionRejection(404, "This result has no available final test metrics.")
            trained = next(candidate for candidate in item.training_results if candidate.result_id == result_id)
            assert item.tested_at is not None
            return fitted, ExecutionSnapshot.model_validate_json(item.snapshot_json), result, item.tested_at, trained

    def delete_experiment(self, experiment_id: UUID) -> None:
        """Remove an experiment and its artifacts after any active training ends."""
        with self.lock:
            latest = self._latest.get(experiment_id)
            if latest is None:
                return
            if self._runs[latest].status in ACTIVE_STATUSES:
                raise ExecutionRejection(409, "Wait for the active execution to finish before deleting this experiment.")
            self._drop_experiment(experiment_id)

    def _drop_experiment(self, experiment_id: UUID) -> None:
        """Release every run and artefact held by the experiment under the lock."""
        runs = [record.execution_id for record in self._runs.values() if record.experiment_id == experiment_id]
        for execution_id in runs:
            del self._runs[execution_id]
            logger.info("execution_removed id=%s experiment=%s", execution_id, experiment_id)
        self._latest.pop(experiment_id, None)

    def delete_dataset(
        self, dataset_id: UUID, confirmed: set[UUID], delete: Callable[[UUID], bool],
    ) -> None:
        """Guard active runs and atomically remove a resident dataset and dependent records."""
        with self.lock:
            records = [item for item in self._runs.values() if item.dataset_id == dataset_id]
            if any(item.status in ACTIVE_STATUSES for item in records):
                raise ExecutionRejection(409, "Wait for the dataset's active execution to finish before deleting it.")
            dependents = [item for item in records if item.status in {"trained", "completed"}]
            if {item.execution_id for item in dependents} != confirmed:
                raise ExecutionRejection(409, "Trained or completed executions reference this dataset. Refresh and confirm their deletion.")
            if not delete(dataset_id):
                raise ExecutionRejection(404, "This dataset is no longer available.")
            for experiment_id in {item.experiment_id for item in dependents}:
                self._drop_experiment(experiment_id)
            # A failed experiment remains editable, even when its original data is gone.
            # Keep its safe failure details until the user deletes the experiment.


execution_store = ExecutionStore()
