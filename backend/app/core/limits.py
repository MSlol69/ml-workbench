"""Centralize environment-configurable budgets for the local process."""
from os import getenv


def positive_limit(name: str, default: int) -> int:
    """Read a positive integer limit and reject invalid startup configuration."""
    value = int(getenv(f"MLWB_{name}", str(default)))
    if value < 1:
        raise ValueError(f"MLWB_{name} must be a positive integer.")
    return value


MAX_MODELS = positive_limit("MAX_MODELS", 8)
MAX_PREPROCESSING = positive_limit("MAX_PREPROCESSING", 8)
MAX_COMBINATIONS = positive_limit("MAX_COMBINATIONS", 64)
MAX_CV_FOLDS = positive_limit("MAX_CV_FOLDS", 20)
MAX_SEARCH_VALUES = positive_limit("MAX_SEARCH_VALUES", 30)
MAX_GRID_COMBINATIONS = positive_limit("MAX_GRID_COMBINATIONS", 500)
MAX_PLANNED_FITS = positive_limit("MAX_PLANNED_FITS", 20_000)
EXPENSIVE_FIT_THRESHOLD = positive_limit("EXPENSIVE_FIT_THRESHOLD", 500)
CV_WORKERS = positive_limit("CV_WORKERS", 1)
MAX_CONCURRENT_RUNS = positive_limit("MAX_CONCURRENT_RUNS", 1)
MAX_EXECUTIONS = positive_limit("MAX_EXECUTIONS", 32)
MAX_RESULTS = positive_limit("MAX_RESULTS", 256)
MAX_ARTIFACT_BYTES = positive_limit("MAX_ARTIFACT_BYTES", 512 * 1024**2)
MAX_EXPORT_BYTES = positive_limit("MAX_EXPORT_BYTES", MAX_ARTIFACT_BYTES + 1024**2)
MAX_CONCURRENT_EXPORTS = positive_limit("MAX_CONCURRENT_EXPORTS", 1)
MAX_LOGISTIC_ITERATIONS = positive_limit("MAX_LOGISTIC_ITERATIONS", 2000)
MAX_ANALYSIS_COLUMNS = positive_limit("MAX_ANALYSIS_COLUMNS", 20)
MAX_ANALYSIS_WORK = positive_limit("MAX_ANALYSIS_WORK", 25_000_000)
MAX_ANALYSIS_REQUESTS = positive_limit("MAX_ANALYSIS_REQUESTS", 2)
MAX_PLOT_POINTS = positive_limit("MAX_PLOT_POINTS", 500)
MAX_PLOT_CATEGORIES = positive_limit("MAX_PLOT_CATEGORIES", 20)
MAX_JSON_BYTES = positive_limit("MAX_JSON_BYTES", 256 * 1024)
MAX_FILE_BYTES = positive_limit("MAX_FILE_BYTES", 10 * 1024**2)
MAX_ROWS = positive_limit("MAX_ROWS", 100_000)
MAX_COLUMNS = positive_limit("MAX_COLUMNS", 100)
MAX_CELLS = positive_limit("MAX_CELLS", 1_000_000)
MAX_DATASET_BYTES = positive_limit("MAX_DATASET_BYTES", 64 * 1024**2)
MAX_DATASETS = positive_limit("MAX_DATASETS", 4)
