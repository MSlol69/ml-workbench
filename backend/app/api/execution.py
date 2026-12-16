"""Publish process-local execution lifecycle and results."""
from time import perf_counter
from uuid import UUID

from fastapi import APIRouter, HTTPException, Response
from starlette.concurrency import run_in_threadpool

from common.logger import get_logger

from ..core.execution_store import ExecutionRejection, execution_store
from ..core.export_transport import prepare_download
from ..schemas.execution import ExecutionDetail, ExecutionRequest, ExecutionSummary, FinalTestRequest, RenameExperiment
from ..services.experiment_execution import InvalidExecution, submit, submit_test
from ..services.result_export import ExportKind
from . import datasets

router = APIRouter()
logger = get_logger(__name__)


@router.post("/experiments/{experiment_id}/executions", status_code=202)
async def start_execution(experiment_id: UUID, request: ExecutionRequest, response: Response) -> ExecutionDetail:
    """Revalidate and queue one idempotent submission outside the event loop."""
    response.headers["Cache-Control"] = "no-store"
    try:
        return await run_in_threadpool(submit, experiment_id, request, datasets.store, execution_store)
    except InvalidExecution as error:
        logger.info("execution_rejected id=%s experiment=%s reason=validation", request.execution_id, experiment_id)
        raise HTTPException(422, error.validation.model_dump()) from None
    except ExecutionRejection as error:
        logger.info("execution_rejected id=%s experiment=%s status=%s", request.execution_id, experiment_id, error.status)
        raise HTTPException(error.status, str(error)) from None
    except Exception as error:
        logger.error("execution_submission_error id=%s type=%s", request.execution_id, type(error).__name__)
        raise HTTPException(500, "Training could not be prepared. Retry or adjust the experiment.") from None


@router.get("/executions")
def list_executions(response: Response) -> list[ExecutionSummary]:
    """Provide current records for local recovery and dataset dependency confirmation."""
    response.headers["Cache-Control"] = "no-store"
    return execution_store.list()


@router.post("/executions/{execution_id}/test", status_code=202)
async def test_execution(execution_id: UUID, request: FinalTestRequest, response: Response) -> ExecutionDetail:
    """Idempotently accept the latest matching trained execution for final testing."""
    response.headers["Cache-Control"] = "no-store"
    try:
        return await run_in_threadpool(submit_test, execution_id, request.configuration, datasets.store, execution_store)
    except ExecutionRejection as error:
        raise HTTPException(error.status, str(error)) from None


@router.get("/executions/{execution_id}")
def get_execution(execution_id: UUID, response: Response) -> ExecutionDetail:
    """Return one execution with authoritative progress and safe result metadata."""
    response.headers["Cache-Control"] = "no-store"
    try:
        return execution_store.detail(execution_id)
    except ExecutionRejection as error:
        raise HTTPException(error.status, str(error)) from None


@router.get(
    "/executions/{execution_id}/results/{result_id}/export",
    response_class=Response,
    responses={200: {"content": {
        "application/zip": {"schema": {"type": "string", "format": "binary"}},
        "application/json": {"schema": {"type": "object"}},
    }}},
)
def export_result(execution_id: UUID, result_id: UUID, kind: ExportKind) -> Response:
    """Download a scoped successful result as a fitted bundle or configuration JSON."""
    started = perf_counter()
    logger.info("export_requested execution=%s result=%s kind=%s", execution_id, result_id, kind)
    try:
        response = prepare_download(execution_store, execution_id, result_id, kind)
    except ExecutionRejection as error:
        logger.info("export_rejected execution=%s result=%s kind=%s status=%s", execution_id, result_id, kind, error.status)
        raise HTTPException(error.status, str(error)) from None
    except Exception as error:
        logger.error("export_error execution=%s result=%s kind=%s type=%s seconds=%.3f",
                     execution_id, result_id, kind, type(error).__name__, perf_counter() - started)
        raise HTTPException(500, "The download could not be prepared. Retry or select a smaller artifact.") from None
    logger.info("export_prepared execution=%s result=%s kind=%s bytes=%s seconds=%.3f",
                execution_id, result_id, kind, response.headers["content-length"], perf_counter() - started)
    return response


@router.patch("/experiments/{experiment_id}/name", status_code=204)
def rename_experiment(experiment_id: UUID, request: RenameExperiment) -> None:
    """Change the visible name without changing historical configuration."""
    try:
        execution_store.rename(experiment_id, request.name)
    except ExecutionRejection as error:
        raise HTTPException(error.status, str(error)) from None


@router.delete("/experiments/{experiment_id}", status_code=204)
def delete_experiment(experiment_id: UUID) -> None:
    """Remove process-local results and stored pipelines for one experiment."""
    try:
        execution_store.delete_experiment(experiment_id)
    except ExecutionRejection as error:
        raise HTTPException(error.status, str(error)) from None
