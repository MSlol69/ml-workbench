from sklearn.pipeline import Pipeline
from sklearn.base import clone, is_classifier, is_regressor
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
    def __init__(self, experiment: Experiment):
        if not isinstance(experiment, Experiment):
            raise TypeError(f"Experiment object expected. Got: {type(experiment)}")
        self.experiment = experiment

    def check_model_type(self) -> str:
        models = self.experiment.models
        model_type=""
        for config in models:
            if is_classifier(config.model):
                if model_type=="regression":
                    raise TypeError("Not all models are of the same type")
                model_type = "classification"
            elif is_regressor(config.model):
                if model_type=="classification":
                    raise TypeError("Not all models are of the same type")
                model_type = "regression"
            else:
                raise ValueError(f"Model {config.model} is neither classifier nor regressor")
        return model_type


    @staticmethod
    def _get_column_types(X_train: pd.DataFrame) -> dict[str, list[str]]:
        numerical_columns = X_train.select_dtypes(include="number").columns.tolist()
        categorical_columns = X_train.select_dtypes(include=["object", "category", "string"]).columns.tolist()
        return {"numerical": numerical_columns,
                "categorical": categorical_columns}

    def _run_combination(self,
                         model_config: ModelConfig,
                         preprocessing_config: PreprocessingConfig,
                         X_train: pd.DataFrame,
                         y_train: pd.Series,
                         X_test: pd.DataFrame,
                         y_true: pd.Series,
                         columns: dict,
                         model_type: str) -> ExperimentResult:


        transformer = build_pipeline(preprocessing_config, columns)


        pipeline = Pipeline([
            ("preprocessing", transformer),
            ("model", clone(model_config.model))
        ])
        pipeline.fit(X_train, y_train)
        y_pred = pipeline.predict(X_test)
        eval_results = evaluate_models(y_true, y_pred, model_type=model_type)

        return ExperimentResult(preprocessing_name=preprocessing_config.name,
                                model_name=model_config.name,
                                pipeline=pipeline,
                                metrics=eval_results)


    def run_experiment(self)-> list[ExperimentResult]:
        models = self.experiment.models
        if not models:
            raise ValueError("No models found")
        model_type = self.check_model_type()

        X_train, X_test, y_train, y_test = self.experiment.split_data()
        preprocessing_configs = self.experiment.preprocessing_configs

        #This should not do any preprocessing
        if not preprocessing_configs:
            preprocessing_configs = [PreprocessingConfig(name="empty_config")]

        results = []
        columns = self._get_column_types(X_train)
        for model in models:
            for preprocessing_config in preprocessing_configs:
                try:
                    result = self._run_combination(
                            model,
                            preprocessing_config,
                            X_train,
                            y_train,
                            X_test,
                            y_test,
                            columns,
                            model_type
                        )
                    results.append(
                        result
                    )
                except Exception:
                    logger.exception(
                        "Model combination failed: model=%s, preprocessing=%s",
                        model.name,
                        preprocessing_config.name,
                    )
        if not results:
            raise RuntimeError("No successful combinations found")
        return results


