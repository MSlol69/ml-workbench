import io

import pandas as pd
from sklearn.datasets import load_iris
from sklearn.linear_model import LogisticRegression
from sklearn.svm import SVC

from backend.ml_engine.datasets.dataset import Dataset
from backend.ml_engine.experiments.experiment import Experiment
from backend.ml_engine.experiments.experiment_runner import ExperimentRunner
from backend.ml_engine.models.model_config import ModelConfig
from backend.ml_engine.preprocessing.preprocessing_config import PreprocessingConfig
from sklearn.datasets import fetch_openml

def main() -> None:
    """Train and compare classifiers on Titanic data fetched from OpenML."""
    titanic = fetch_openml(as_frame=True, data_id=40945, parser="liac-arff").frame
    titanic = titanic[["age", "fare", "sex", "embarked", "survived"]]
    dataset = Dataset(io.StringIO(titanic.to_csv(index=False)), name="Titanic")
    dataset.set_y_label("survived")

    models = [
        ModelConfig(
            name="Logistic Regression",
            model=LogisticRegression(max_iter=1000),
        ),
        ModelConfig(name="SVM", model=SVC()),
    ]

    preprocessing_configs = [
        PreprocessingConfig(name="standard", numerical_scaler="StandardScaler",missing_numerical_values="median", missing_categorical_values="most_frequent", categorical_encoding="OneHotEncoder"),
        PreprocessingConfig(name="minmax", numerical_scaler="MinMaxScaler", missing_numerical_values="median",missing_categorical_values="most_frequent",categorical_encoding="OneHotEncoder"),
    ]

    experiment = Experiment(
        name="Iris classification",
        dataset=dataset,
        models=models,
        preprocessing_configs=preprocessing_configs,
        test_size=0.2,
        random_state=42,
    )

    results = ExperimentRunner(experiment).run_experiment()
    comparison = pd.DataFrame([
        {
            "model_name": result.model_name,
            "preprocessing_name": result.preprocessing_name,
            **result.metrics,
        }
        for result in results
    ])

    print(comparison.to_string(index=False))


if __name__ == "__main__":
    main()