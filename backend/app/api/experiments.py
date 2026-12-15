"""Expose read-only experiment catalog and draft validation routes."""

from fastapi import APIRouter, Response
from starlette.concurrency import run_in_threadpool

from ..schemas.experiment_configuration import ConfigurationCatalog, ConfigurationValidation, ExperimentConfiguration
from ..services.configuration_catalog import get_catalog
from ..services.configuration_validation import validate_configuration
from . import datasets

router = APIRouter()


@router.get("/options")
async def list_options() -> ConfigurationCatalog:
    """Return server-owned editable options without Python constructors."""
    return get_catalog()


@router.post("/experiments/validate")
async def validate_experiment(
    configuration: ExperimentConfiguration, response: Response,
) -> ConfigurationValidation:
    """Validate a submitted draft without training, mutation or persistence.

    Args:
        configuration: Explicit current browser-owned configuration snapshot.
        response: Outgoing response used to disable browser caching.

    Returns:
        Readiness, scoped blocking errors and nonblocking warnings.
    """
    response.headers["Cache-Control"] = "no-store"
    dataset_id = configuration.dataset_id
    entry = datasets.store.get(dataset_id) if dataset_id is not None else None
    # Target validation can scan the entire resident table. Keep that work
    # off the event loop so health and user navigation remain responsive.
    validation = await run_in_threadpool(validate_configuration, configuration, entry)
    if entry is not None and dataset_id is not None and datasets.store.get(dataset_id) is not entry:
        # A concurrent removal makes the result stale even if the frame is
        # still readable because this request held a local reference.
        return validate_configuration(configuration, None)
    return validation
