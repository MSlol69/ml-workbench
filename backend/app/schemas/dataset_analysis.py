"""Describe the bounded statistical analysis API."""
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field

from backend.ml_engine.datasets.analysis import ColumnStatistics, CorrelationMethod
from backend.ml_engine.datasets.exploration import AnalysisMethod, Exploration
from backend.ml_engine.datasets.validation import Task

from ..core.limits import MAX_ANALYSIS_COLUMNS
from ..services.dataset_upload import MAX_HEADER_CHARS
from .experiment_configuration import SplitSettings

ColumnName = Annotated[str, Field(strict=True, max_length=MAX_HEADER_CHARS)]


class AnalysisScope(BaseModel):
    """Select all parsed rows or the training positions of a concrete holdout."""

    model_config = ConfigDict(extra="forbid")
    scope: Literal["full", "training"] = "full"
    target: ColumnName | None = None
    task: Task | None = None
    split: SplitSettings = Field(default_factory=SplitSettings)


class AnalysisRequest(AnalysisScope):
    """Select one allowlisted analysis and its ordered columns."""

    method: AnalysisMethod
    columns: list[ColumnName] = Field(default_factory=list, max_length=MAX_ANALYSIS_COLUMNS)
    coefficient: CorrelationMethod = "pearson"


class StatisticsResponse(BaseModel):
    """Report the scope, row count and ordered per-column statistics."""

    scope: Literal["full", "training"]
    rows: int
    columns: list[ColumnStatistics]
    max_analysis_columns: int = MAX_ANALYSIS_COLUMNS


class AnalysisResponse(BaseModel):
    """Report selected scope and visualization-ready data."""

    scope: Literal["full", "training"]
    rows: int
    result: Exploration
