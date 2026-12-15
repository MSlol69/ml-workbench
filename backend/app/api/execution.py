"""Publish process-local execution lifecycle and results."""
from uuid import UUID

from fastapi import APIRouter, HTTPException, Response
from starlette.concurrency import run_in_threadpool

from common.logger import get_logger

from ..core.execution_store import ExecutionRejection, execution_store
from ..schemas.execution import ExecutionDetail, ExecutionRequest, ExecutionSummary, RenameExperiment
from ..services.experiment_execution import InvalidExecution, submit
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


@router.get("/executions/{execution_id}")
def get_execution(execution_id: UUID, response: Response) -> ExecutionDetail:
    """Return one execution with authoritative progress and safe result metadata."""
    response.headers["Cache-Control"] = "no-store"
    try:
        return execution_store.detail(execution_id)
    except ExecutionRejection as error:
        raise HTTPException(error.status, str(error)) from None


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
