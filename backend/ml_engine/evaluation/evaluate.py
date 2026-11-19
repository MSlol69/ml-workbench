import pandas as pd
from sklearn.metrics import precision_recall_fscore_support, accuracy_score
from sklearn.metrics import mean_absolute_error, r2_score, root_mean_squared_error

def evaluate_models(y_true, y_pred, model_type: str) -> dict[str, float]:

    if model_type == "classification":
        return _evaluate_classification(y_true, y_pred)
    elif model_type == "regression":
        return _evaluate_regression(y_true, y_pred)
    else:
        raise ValueError(f"Unknown model type {model_type}")

def _evaluate_classification(y_true, y_pred)-> dict[str, float]:
    precision, recall, f1score, support = precision_recall_fscore_support(y_true, y_pred, average='macro', zero_division=0)
    accuracy = accuracy_score(y_true, y_pred)
    metrics = {"accuracy": accuracy, "precision": precision, "recall": recall, "f1score": f1score}
    return metrics

def _evaluate_regression(y_true, y_pred)-> dict[str, float]:
    abs_error = mean_absolute_error(y_true, y_pred)
    r2 = r2_score(y_true, y_pred)
    root_mean_sqr_error = root_mean_squared_error(y_true, y_pred)
    metrics = {"mean_absolute_error": abs_error, "r2_score": r2, "root_mean_squared_error": root_mean_sqr_error}
    return metrics