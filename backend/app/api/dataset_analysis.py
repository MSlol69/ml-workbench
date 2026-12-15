"""Expose full-data and holdout EDA without requiring a ready experiment."""
from collections.abc import Callable
from typing import TypeVar
from uuid import UUID

from fastapi import APIRouter, HTTPException, Response
from starlette.concurrency import run_in_threadpool

from backend.ml_engine.datasets.validation import DatasetValidationError

from ..core.dataset_store import StoredDataset
from ..schemas.dataset_analysis import AnalysisRequest, AnalysisResponse, AnalysisScope, StatisticsResponse
from ..services.dataset_analysis import analysis_slots, dataset_exploration, dataset_statistics
from . import datasets

router = APIRouter()
AnalysisResult = TypeVar("AnalysisResult", StatisticsResponse, AnalysisResponse)


async def _analyze(
    dataset_id: UUID, response: Response, operation: Callable[[StoredDataset], AnalysisResult],
) -> AnalysisResult:
    """Bound concurrent statistics work and reject results for deleted datasets."""
    response.headers["Cache-Control"] = "no-store"
    entry = datasets.store.get(dataset_id)
    if entry is None:
        raise HTTPException(404, datasets.MISSING_DATASET_DETAIL)

    def perform() -> AnalysisResult:
        """Hold a workload slot until the worker actually exits."""
        if not analysis_slots.acquire(blocking=False):
            raise HTTPException(429, "Analysis is busy. Try again shortly.")
        try:
            return operation(entry)
        finally:
            analysis_slots.release()

    try:
        result = await run_in_threadpool(perform)
    except DatasetValidationError as error:
        raise HTTPException(413 if error.code == "analysis_limit" else 422, str(error)) from None
    if datasets.store.get(dataset_id) is not entry:
        raise HTTPException(404, datasets.MISSING_DATASET_DETAIL)
    return result


@router.post("/datasets/{dataset_id}/statistics")
async def statistics(dataset_id: UUID, request: AnalysisScope, response: Response) -> StatisticsResponse:
    """Return descriptive statistics for the requested partition."""
    return await _analyze(dataset_id, response, lambda entry: dataset_statistics(entry, request))


@router.post("/datasets/{dataset_id}/analysis")
async def exploration(dataset_id: UUID, request: AnalysisRequest, response: Response) -> AnalysisResponse:
    """Run one requested exploratory visualization."""
    return await _analyze(dataset_id, response, lambda entry: dataset_exploration(entry, request))
