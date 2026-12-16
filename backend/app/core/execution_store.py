"""Own process-local execution state, artifact references and lifecycle transitions."""
from collections.abc import Callable
from dataclasses import dataclass, field
from threading import RLock
from time import perf_counter
from uuid import UUID

from sklearn.pipeline import Pipeline

from common.logger import get_logger

from ..schemas.execution import (
    CandidateIdentity, CandidateResult, ExecutionDetail, ExecutionSnapshot, ExecutionStatus, ExecutionSummary,
)
from .limits import MAX_ARTIFACT_BYTES, MAX_CONCURRENT_RUNS, MAX_EXECUTIONS, MAX_RESULTS

logger = get_logger(__name__)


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
    status: ExecutionStatus = "running"
    current: CandidateIdentity | None = None
    results: list[CandidateResult] = field(default_factory=list)
    pipelines: dict[UUID, Pipeline] = field(default_factory=dict)
    artifact_bytes: int = 0
    started: float = field(default_factory=perf_counter)
    ended: float | None = None
    message: str | None = None
    successful: int = 0

    def summary(self) -> ExecutionSummary:
        """Copy progress for serialization without exposing mutable storage."""
        return ExecutionSummary(
            execution_id=self.execution_id, experiment_id=self.experiment_id,
            dataset_id=self.dataset_id, name=self.name, status=self.status, total=len(self.candidates),
            completed=len(self.results), successful=self.successful, failed=len(self.results) - self.successful,
            current=self.current, elapsed=(self.ended if self.ended is not None else perf_counter()) - self.started,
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
                return None
            if record.experiment_id != experiment_id or record.submission != submission:
                raise ExecutionRejection(409, "This execution ID already belongs to a different submission.")
            return self.detail(execution_id)

    def register(self, record: StoredExecution) -> None:
        """Reserve execution and candidate capacity before dispatch."""
        with self.lock:
            current_id = self._latest.get(record.experiment_id)
            if current_id is not None and self._runs[current_id].status != "failed":
                raise ExecutionRejection(409, "This experiment is locked. Duplicate it to change training settings.")
            self._check_name(record.experiment_id, record.name)
            if sum(item.status == "running" for item in self._runs.values()) >= self.max_concurrent:
                raise ExecutionRejection(429, "Training capacity is busy. Wait for a running execution to finish.")
            reserved = sum(len(item.candidates) for item in self._runs.values())
            if len(self._runs) >= self.max_runs or reserved + len(record.candidates) > self.max_results:
                raise ExecutionRejection(409, "Execution storage is full. Delete an experiment to release results.")
            if sum(item.artifact_bytes for item in self._runs.values()) >= self.max_bytes:
                raise ExecutionRejection(409, "Artifact storage is full. Delete an experiment to release pipelines.")
            self._runs[record.execution_id] = record
            self._latest[record.experiment_id] = record.execution_id

    def detail(self, execution_id: UUID) -> ExecutionDetail:
        """Return a consistent progress and result snapshot."""
        with self.lock:
            item = self._require(execution_id)
            return ExecutionDetail(
                **item.summary().model_dump(), snapshot=ExecutionSnapshot.model_validate_json(item.snapshot_json),
                results=tuple(item.results), message=item.message,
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

    def record_result(
        self, execution_id: UUID, result: CandidateResult, pipeline: Pipeline | None, estimate: int,
    ) -> CandidateResult:
        """Commit a result and its artifact together, subject to the remaining artifact budget."""
        with self.lock:
            record = self._require(execution_id)
            if pipeline is not None:
                if sum(item.artifact_bytes for item in self._runs.values()) + estimate <= self.max_bytes:
                    record.pipelines[result.result_id] = pipeline
                    record.artifact_bytes += estimate
                    record.successful += 1
                else:
                    result = result.model_copy(update={
                        "metrics": None, "plot": None, "failure": "resource",
                        "message": "Artifact storage is full. Free stored pipelines or increase the artifact limit.",
                    })
            record.results.append(result)
            record.current = None
            return result

    def finish(self, execution_id: UUID, message: str | None = None) -> ExecutionSummary:
        """Publish a terminal state while preserving already successful results."""
        with self.lock:
            record = self._require(execution_id)
            record.current = None
            record.status = "completed" if record.successful else "failed"
            record.ended = perf_counter()
            record.message = message if message else (
                None if record.successful else "All candidates failed. Review their failures and adjust the configuration."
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
    ) -> tuple[Pipeline, ExecutionSnapshot, CandidateResult]:
        """Capture a fitted reference and its historical metadata before deletion can intervene."""
        with self.lock:
            fitted = self.pipeline(execution_id, result_id)
            item = self._require(execution_id)
            result = next(result for result in item.results if result.result_id == result_id)
            return fitted, ExecutionSnapshot.model_validate_json(item.snapshot_json), result

    def delete_experiment(self, experiment_id: UUID) -> None:
        """Remove an experiment and its artifacts after any active training ends."""
        with self.lock:
            latest = self._latest.get(experiment_id)
            if latest is None:
                return
            if self._runs[latest].status == "running":
                raise ExecutionRejection(409, "Wait for training to finish before deleting this experiment.")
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
            if any(item.status == "running" for item in records):
                raise ExecutionRejection(409, "Wait for the dataset's active training to finish before deleting it.")
            if {item.execution_id for item in records if item.status == "completed"} != confirmed:
                raise ExecutionRejection(409, "Completed results reference this dataset. Refresh and confirm their deletion.")
            if not delete(dataset_id):
                raise ExecutionRejection(404, "This dataset is no longer available.")
            for experiment_id in {item.experiment_id for item in records if item.status == "completed"}:
                self._drop_experiment(experiment_id)
            # A failed experiment remains editable, even when its original data is gone.
            # Keep its safe failure details until the user deletes the experiment.


execution_store = ExecutionStore()
