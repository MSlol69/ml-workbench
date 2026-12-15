"""Assemble the ML Workbench HTTP application."""

from fastapi import FastAPI, Request
from fastapi.exception_handlers import request_validation_exception_handler
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.routing import APIRoute

from .api import datasets, experiments, health

app = FastAPI(title="ML Workbench")
app.include_router(health.router, prefix="/api")
app.include_router(datasets.router, prefix="/api")
app.include_router(experiments.router, prefix="/api")


@app.exception_handler(RequestValidationError)
async def configuration_request_error(request: Request, error: RequestValidationError) -> JSONResponse:
    """Keep new configuration schema errors actionable without echoing raw input.

    Args:
        request: Failed request whose matched route identifies the contract.
        error: Validation details generated before the handler runs.

    Returns:
        A 422 response with JSON-safe error details.
    """
    route = request.scope.get("route")
    if isinstance(route, APIRoute) and route.endpoint in {
        datasets.update_dataset_target, experiments.validate_experiment,
    }:
        # A JSON number can overflow to infinity during decoding. Omitting the
        # input payload also prevents that value from breaking error serialization.
        detail = [
            {"loc": issue["loc"], "msg": issue["msg"], "type": issue["type"]}
            for issue in error.errors()
        ]
        return JSONResponse({"detail": detail}, status_code=422)
    return await request_validation_exception_handler(request, error)
