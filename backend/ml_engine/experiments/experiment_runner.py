from collections.abc import Callable, Iterator
from time import perf_counter
from sklearn.pipeline import Pipeline
from sklearn.base import clone
from sklearn.preprocessing import FunctionTransformer
from .experiment import Experiment
from backend.ml_engine.datasets.validation import get_feature_types, require_observed_features
from backend.ml_engine.preprocessing.pipeline_builder import build_pipeline
from .experiment_result import CandidateAttempt, CandidateFailure, ExperimentResult
from backend.ml_engine.evaluation.visualization import evaluation_plot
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
        self.plot_limits: tuple[int, int] | None = None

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
        return get_feature_types(X_train)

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
        try:
            transformer = (
                FunctionTransformer() if preprocessing_config.is_noop else build_pipeline(preprocessing_config, columns)
            )
            pipeline = Pipeline([("preprocessing", transformer), ("model", clone(model_config.model))])
            # Fit transformers with the estimator so holdout rows cannot affect learned statistics.
            pipeline.fit(X_train, y_train)
        except (ValueError, TypeError, ArithmeticError):
            raise CandidateFailure("training") from None
        try:
            y_pred = pipeline.predict(X_test)
        except (ValueError, TypeError, ArithmeticError):
            raise CandidateFailure("prediction") from None
        try:
            eval_results = evaluate_models(y_true, y_pred, model_type=model_type)
            plot = evaluation_plot(y_true, y_pred, model_type, *self.plot_limits) if self.plot_limits else None
        except (ValueError, TypeError, ArithmeticError):
            raise CandidateFailure("evaluation") from None

        return ExperimentResult(preprocessing_name=preprocessing_config.name,
                                model_name=model_config.name,
                                pipeline=pipeline,
                                metrics=eval_results, plot=plot)


    def run_experiment(self) -> list[ExperimentResult]:
        """Evaluate each configured combination on the same holdout split.

        Returns:
            Successful results in candidate iteration order.

        Raises:
            ValueError: Models are missing or an experiment input fails validation.
            TypeError: The candidate models mix classification and regression.
            RuntimeError: All attempted combinations failed.
        """
        results = [attempt.result for attempt in self.iter_attempts(legacy_logging=True) if attempt.result is not None]
        if not results:
            raise RuntimeError(
                "No successful combinations found. Check model and preprocessing compatibility with the data."
            )
        return results

    def iter_attempts(
        self, on_start: Callable[[int], None] | None = None, *, legacy_logging: bool = False,
    ) -> Iterator[CandidateAttempt]:
        """Yield every timed attempt, sharing one split and continuing after candidate failure."""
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

        columns = self._get_column_types(X_train)
        require_observed_features(X_train, X_test)
        for model_index, model in enumerate(models):
            for preprocessing_index, preprocessing_config in enumerate(preprocessing_configs):
                index = model_index * len(preprocessing_configs) + preprocessing_index
                if on_start is not None:
                    on_start(index)
                started = perf_counter()
                try:
                    result = self._run_combination(
                        model, preprocessing_config, X_train, y_train, X_test, y_test, columns, model_type,
                    )
                except Exception as error:
                    if legacy_logging:
                        safe_error = RuntimeError(type(error).__name__)
                        logger.error(
                            "Model combination failed: model=%s, preprocessing=%s",
                            model.name, preprocessing_config.name,
                            exc_info=(RuntimeError, safe_error, error.__traceback__),
                        )
                    failure = error.stage if isinstance(error, CandidateFailure) else "internal"
                    if isinstance(error, MemoryError):
                        failure = "resource"
                    yield CandidateAttempt(index, perf_counter() - started, None, failure)
                else:
                    yield CandidateAttempt(index, perf_counter() - started, result)
