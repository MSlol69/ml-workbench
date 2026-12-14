"""Assemble the ML Workbench HTTP application."""

from fastapi import FastAPI

from .api import datasets, health

app = FastAPI(title="ML Workbench")
app.include_router(health.router, prefix="/api")
app.include_router(datasets.router, prefix="/api")
