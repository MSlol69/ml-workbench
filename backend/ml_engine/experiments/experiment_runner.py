from sklearn.pipeline import Pipeline
from sklearn.base import clone
from .experiment import Experiment
from backend.ml_engine.preprocessing.pipeline_builder import build_pipeline
from .experiment_result import ExperimentResult
from backend.ml_engine.models.model_config import ModelConfig
from backend.ml_engine.preprocessing.preprocessing_config import PreprocessingConfig
import pandas as pd
from backend.ml_engine.evaluation.evaluate import evaluate_models
from common.logger import get_logger
logger = get_logger(__name__)


class ExperimentRunner:
    """Train and compare candidate pipelines using a shared holdout split.

    Attributes:
        experiment: Experiment containing the dataset and candidate configurations.
    """
    def __init__(self, experiment: Experiment) -> None:
        """Bind the runner to an experiment.

        Args:
            experiment: Experiment to execute.

        Raises:
            TypeError: The supplied object is not an Experiment.
        """
        if not isinstance(experiment, Experiment):
            raise TypeError(f"Experiment object expected. Got: {type(experiment)}")
        self.experiment = experiment

    def check_model_type(self) -> str:
        """Determine the task shared by all candidate estimators.

        Returns:
            Classification or regression, or an empty string when there are no models.

        Raises:
            TypeError: Classifiers and regressors are mixed.
            ValueError: An estimator is neither a classifier nor a regressor.
        """
        return self.experiment.model_task()


    @staticmethod
    def _get_column_types(X_train: pd.DataFrame) -> dict[str, list[str]]:
        """Partition training feature columns into numeric and categorical groups.

        Args:
            X_train: Training features from which to read column types.

        Returns:
            Column names grouped under numerical and categorical.

        Raises:
            ValueError: At least one feature column has an unsupported dtype.
        """
        numerical_columns = X_train.select_dtypes(
            include="number", exclude=["timedelta", "complex"]
        ).columns.tolist()
        categorical_columns = X_train.select_dtypes(include=["object", "category", "string", "bool"]).columns.tolist()
        supported_columns = set(numerical_columns + categorical_columns)
        unsupported = [
            f"{column!r} ({dtype})" for column, dtype in X_train.dtypes.items()
            if column not in supported_columns
        ]
        if unsupported:
            raise ValueError(
                f"Not all columns can be resolved: {', '.join(unsupported)}. "
                "Remove these columns or convert them to supported feature types before training."
            )
        return {"numerical": numerical_columns,
                "categorical": categorical_columns}

    def _run_combination(self,
                         model_config: ModelConfig,
                         preprocessing_config: PreprocessingConfig,
                         X_train: pd.DataFrame,
                         y_train: pd.Series,
                         X_test: pd.DataFrame,
                         y_true: pd.Series,
                         columns: dict[str, list[str]],
                         model_type: str) -> ExperimentResult:
        """Fit one candidate pipeline and score its holdout predictions.

        Args:
            model_config: Estimator configuration to clone for this pipeline.
            preprocessing_config: Transformer options for this candidate.
            X_train: Features used to fit the pipeline.
            y_train: Training targets.
            X_test: Features reserved for evaluation.
            y_true: Holdout targets.
            columns: Numeric and categorical feature names.
            model_type: Classification or regression task used for scoring.

        Returns:
            The fitted candidate pipeline and its evaluation metrics.
        """
        transformer = (
            "passthrough"
            if preprocessing_config.is_noop
            else build_pipeline(preprocessing_config, columns)
        )
        pipeline = Pipeline([
            ("preprocessing", transformer),
            ("model", clone(model_config.model))
        ])
        # Fit transformers with the estimator so holdout rows cannot affect learned statistics.
        pipeline.fit(X_train, y_train)
        y_pred = pipeline.predict(X_test)
        eval_results = evaluate_models(y_true, y_pred, model_type=model_type)

        return ExperimentResult(preprocessing_name=preprocessing_config.name,
                                model_name=model_config.name,
                                pipeline=pipeline,
                                metrics=eval_results)


    def run_experiment(self) -> list[ExperimentResult]:
        """Evaluate each configured combination on the same holdout split.

        Returns:
            Successful results in candidate iteration order.

        Raises:
            ValueError: Models are missing or an experiment input fails validation.
            TypeError: The candidate models mix classification and regression.
            RuntimeError: All attempted combinations failed.
        """
        models = self.experiment.models
        if not models:
            raise ValueError("No models found")
        model_type = self.check_model_type()

        X_train, X_test, y_train, y_test = self.experiment.split_data()
        if not (
            isinstance(X_train, pd.DataFrame) and isinstance(X_test, pd.DataFrame)
            and isinstance(y_train, pd.Series) and isinstance(y_test, pd.Series)
        ):
            raise TypeError("Expected feature frames and target series from the train/test split.")
        preprocessing_configs = self.experiment.preprocessing_configs

        # Keep a candidate for each model even when no preprocessing options are selected.
        if not preprocessing_configs:
            preprocessing_configs = [PreprocessingConfig(name="empty_config")]

        results = []
        columns = self._get_column_types(X_train)
        if not any(
            values.notna().any()
            for features in (X_train, X_test)
            for _, values in features.items()
        ):
            raise ValueError("The dataset has no observed feature values. Provide at least one usable feature.")
        for model in models:
            for preprocessing_config in preprocessing_configs:
                try:
                    results.append(
                        self._run_combination(
                            model,
                            preprocessing_config,
                            X_train,
                            y_train,
                            X_test,
                            y_test,
                            columns,
                            model_type
                        )
                    )
                except Exception as error:
                    # Keep the failing stack and error type without logging messages containing row values.
                    safe_error = RuntimeError(type(error).__name__)
                    logger.error(
                        "Model combination failed: model=%s, preprocessing=%s",
                        model.name,
                        preprocessing_config.name,
                        exc_info=(RuntimeError, safe_error, error.__traceback__),
                    )
        if not results:
            raise RuntimeError(
                "No successful combinations found. Check model and preprocessing compatibility with the data."
            )
        return results
