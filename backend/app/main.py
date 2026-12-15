"""Assemble the ML Workbench HTTP application."""

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from common.logger import configure_logging

from .api import dataset_analysis, datasets, execution, experiments, health

from .core.request_limits import JsonBodyLimit

configure_logging()

app = FastAPI(title="ML Workbench")
app.add_middleware(JsonBodyLimit)
app.include_router(health.router, prefix="/api")
app.include_router(datasets.router, prefix="/api")
app.include_router(experiments.router, prefix="/api")
app.include_router(dataset_analysis.router, prefix="/api")
app.include_router(execution.router, prefix="/api")


@app.exception_handler(RequestValidationError)
async def configuration_request_error(request: Request, error: RequestValidationError) -> JSONResponse:
    """Keep new configuration schema errors actionable without echoing raw input.

    Args:
        request: Failed request whose matched route identifies the contract.
        error: Validation details generated before the handler runs.

    Returns:
        A 422 response with JSON-safe error details.
    """
    # Do not echo possibly sensitive or non-finite invalid inputs.
    detail = [{"loc": issue["loc"], "msg": issue["msg"], "type": issue["type"]} for issue in error.errors()]
    return JSONResponse({"detail": detail}, status_code=422)
