from sklearn.pipeline import Pipeline
from sklearn.base import clone
from .experiment import Experiment
from backend.ml_engine.preprocessing.pipeline_builder import build_pipeline
from .experiment_result import ExperimentResult
from backend.ml_engine.models.model_config import ModelConfig
from backend.ml_engine.preprocessing.preprocessing_config import PreprocessingConfig
import pandas as pd


class ExperimentRunner:
    def __init__(self, experiment: Experiment):
        if not isinstance(experiment, Experiment):
            raise TypeError(f"Experiment object expected. Got: {type(experiment)}")
        self.experiment = experiment

    @staticmethod
    def _get_column_types(X_train: pd.DataFrame) -> dict[str, list[str]]:
        numerical_columns = X_train.select_dtypes(include="number").columns.tolist()
        categorical_columns = X_train.select_dtypes(include=["object", "category", "string"]).columns.tolist()
        return {"numerical": numerical_columns,
                "categorical": categorical_columns}

    @staticmethod
    def _run_combination(model_config: ModelConfig,
                         preprocessing_config: PreprocessingConfig,
                         X_train: pd.DataFrame,
                         y_train: pd.Series,
                         X_test: pd.DataFrame,
                         columns: dict) -> ExperimentResult:


        transformer = build_pipeline(preprocessing_config, columns)
        pipeline = Pipeline([
            ("preprocessing", transformer),
            ("model", clone(model_config.model))
        ])
        pipeline.fit(X_train, y_train)
        #y_pred = pipeline.predict(X_test)

        return ExperimentResult(preprocessing_name=preprocessing_config.name,
                                model_name=model_config.name,
                                pipeline=pipeline)


    def run_experiment(self)-> list[ExperimentResult]:
        models = self.experiment.models
        if not models:
            raise ValueError("No models found")

        X_train, X_test, y_train, y_test = self.experiment.split_data()
        preprocessing_configs = self.experiment.preprocessing_configs

        #This should not do any preprocessing
        if not preprocessing_configs:
            preprocessing_configs = [PreprocessingConfig(name="empty_config")]

        results = []
        columns = self._get_column_types(X_train)
        for model in models:
            for preprocessing_config in preprocessing_configs:
                results.append(self._run_combination(model, preprocessing_config, X_train, y_train, X_test, columns))
        return results


