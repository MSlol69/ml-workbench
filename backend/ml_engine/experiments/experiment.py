from numbers import Integral, Real
from typing import Literal

import numpy as np
import pandas as pd
from pandas.api.types import is_bool_dtype, is_complex_dtype, is_numeric_dtype
from sklearn.base import is_classifier, is_regressor
from sklearn.model_selection import train_test_split
from sklearn.utils.multiclass import type_of_target

from backend.ml_engine.datasets.dataset import Dataset
from backend.ml_engine.models.model_config import ModelConfig
from backend.ml_engine.preprocessing.preprocessing_config import PreprocessingConfig

class Experiment:
    """Define a dataset, split, and candidate configurations for a run.

    Attributes:
        dataset: Dataset supplying the features and target values.
        target: Optional run-specific target column.
        name: Experiment display name.
        test_size: Fraction reserved for the holdout.
        random_state: Seed used for splitting.
        models: Configured models, exposed as a copy of the list.
        preprocessing_configs: Configured preprocessing options, exposed as a copy of the list.
    """
    def __init__(
        self,
        dataset: Dataset | None = None,
        name: str = "",
        test_size: float = 0.2,
        random_state: int = 42,
        models: list[ModelConfig] | None = None,
        preprocessing_configs: list[PreprocessingConfig] | None = None,
        *,
        target: str | None = None,
    ) -> None:
        """Store the dataset, split settings, and optional candidate lists.

        Args:
            dataset: Dataset for this run, or None until it is assigned.
            name: Experiment display name.
            test_size: Fraction reserved for testing.
            random_state: Seed passed to the split function.
            models: Optional list of model configurations.
            preprocessing_configs: Optional list of preprocessing configurations.
            target: Run-specific target column, or None to use the dataset selection.

        Raises:
            ValueError: A candidate collection or one of its entries is invalid.
        """
        self.dataset = dataset
        self.target = target
        self.test_size = test_size
        self.random_state = random_state
        self.name = name
        self.models = models
        self.preprocessing_configs = preprocessing_configs

    def model_task(self) -> Literal["classification", "regression", ""]:
        """Determine the task shared by the model configurations.

        Returns:
            The shared task, or an empty string when there are no models.

        Raises:
            TypeError: The model configurations mix classifiers and regressors.
            ValueError: A model supports neither task.
        """
        task: Literal["classification", "regression", ""] = ""
        for config in self._models:
            candidate_task: Literal["classification", "regression"]
            if is_classifier(config.model):
                candidate_task = "classification"
            elif is_regressor(config.model):
                candidate_task = "regression"
            else:
                raise ValueError("Configured model is neither classifier nor regressor")
            if task and task != candidate_task:
                raise TypeError("Not all models are of the same type")
            task = candidate_task
        return task

    def split_data(self) -> list[pd.DataFrame | pd.Series]:
        """Split the dataset, stratifying when the candidates are classifiers.

        Returns:
            Training features, test features, training targets, and test targets, in that order.

        Raises:
            ValueError: The dataset, target, or split settings are invalid or infeasible.
            TypeError: The model configurations mix classifiers and regressors.
        """
        if self.dataset is None:
            raise ValueError("No dataset provided")
        if (
            isinstance(self.test_size, bool)
            or not isinstance(self.test_size, Real)
            or not 0 < self.test_size < 1
        ):
            raise ValueError("test_size must be a fraction strictly between 0 and 1.")
        if (
            isinstance(self.random_state, bool)
            or not isinstance(self.random_state, Integral)
            or not 0 <= self.random_state <= 2**32 - 1
        ):
            raise ValueError("random_state must be an integer between 0 and 4294967295.")

        X, y = self.dataset.get_features_target(self.target)
        if X.shape[1] == 0:
            raise ValueError("Select a dataset with at least one feature column besides the target.")
        if y.isna().any():
            raise ValueError("The target contains missing values. Provide a label for every row.")
        if is_numeric_dtype(y.dtype) and not np.isfinite(y.to_numpy()).all():
            raise ValueError("The target must contain only finite values.")

        task = self.model_task()
        if task == "regression" and (
            not is_numeric_dtype(y.dtype) or is_bool_dtype(y.dtype) or is_complex_dtype(y.dtype)
        ):
            raise ValueError("Regression requires a real numeric target.")
        class_count = 0
        if task == "classification":
            classification_error = "Classification requires discrete class labels, such as strings or integers."
            try:
                target_type = type_of_target(y)
            except (TypeError, ValueError):
                raise ValueError(classification_error) from None
            if target_type not in {"binary", "multiclass"}:
                raise ValueError(classification_error)
            class_count = y.nunique()
            if class_count < 2:
                raise ValueError("Classification requires at least two classes in the target.")

        try:
            train_rows, test_rows = train_test_split(
                range(len(y)),
                test_size=float(self.test_size),
                random_state=int(self.random_state),
                stratify=y if class_count else None,
            )
        except ValueError:
            if class_count:
                raise ValueError(
                    "Stratified train/test split is infeasible. Adjust test_size or add more rows per class."
                ) from None
            raise ValueError("Cannot create a train/test split. Adjust test_size or add more rows.") from None

        y_train, y_test = y.iloc[train_rows], y.iloc[test_rows]
        # Proportional rounding can omit a rare class even if both partitions are large enough.
        if class_count and (y_train.nunique() != class_count or y_test.nunique() != class_count):
            raise ValueError(
                "Stratified train/test split leaves a class out of a partition. "
                "Adjust test_size or add more rows for rare classes."
            )
        return [X.iloc[train_rows], X.iloc[test_rows], y_train, y_test]

    @property
    def models(self) -> list[ModelConfig]:
        """Return a shallow copy of the configured model list."""
        return self._models.copy()

    @models.setter
    def models(self, models: list[ModelConfig] | None) -> None:
        """Validate and replace the configured models.

        Args:
            models: List of model configurations, or None to clear the list.

        Raises:
            ValueError: The input is not a list of model configurations or None.
        """
        if models is None:
            models = []
        if not isinstance(models, list):
            raise ValueError("Models must be a list")
        for model in models:
            if not isinstance(model, ModelConfig):
                raise ValueError("Model needs to be a ModelConfig object")
        self._models = models.copy()

    def add_model(self, model: ModelConfig)->None:
        """Add a model configuration to the experiment.

        Args:
            model: Model configuration to append.

        Raises:
            ValueError: The supplied object is not a ModelConfig.
        """
        if not isinstance(model, ModelConfig):
            raise ValueError("Model needs to be a ModelConfig object")
        self._models.append(model)

    def remove_model(self, model: ModelConfig) -> bool:
        """Remove the first matching model configuration.

        Args:
            model: Model configuration to remove.

        Returns:
            True if an entry was removed, otherwise False.

        Raises:
            ValueError: The supplied object is not a ModelConfig.
        """
        if not isinstance(model, ModelConfig):
            raise ValueError("Model needs to be a ModelConfig object")
        if model not in self._models:
            return False
        self._models.remove(model)
        return True

    @property
    def preprocessing_configs(self) -> list[PreprocessingConfig]:
        """Return a shallow copy of the configured preprocessing list."""
        return self._preprocessing_configs.copy()

    @preprocessing_configs.setter
    def preprocessing_configs(self, preprocessing_configs: list[PreprocessingConfig] | None) -> None:
        """Validate and replace the preprocessing configurations.

        Args:
            preprocessing_configs: List of configurations, or None to clear the list.

        Raises:
            ValueError: The input is not a list of preprocessing configurations or None.
        """
        if preprocessing_configs is None:
            preprocessing_configs = []
        if not isinstance(preprocessing_configs, list):
            raise ValueError("preprocessing_configs must be a list")
        for config in preprocessing_configs:
            if not isinstance(config, PreprocessingConfig):
                raise ValueError("config needs to be a PreprocessingConfig object")
        self._preprocessing_configs = preprocessing_configs.copy()

    def add_preprocessing_config(self, preprocessing_config: PreprocessingConfig)->None:
        """Add a preprocessing configuration to the experiment.

        Args:
            preprocessing_config: Preprocessing configuration to append.

        Raises:
            ValueError: The supplied object is not a PreprocessingConfig.
        """
        if not isinstance(preprocessing_config, PreprocessingConfig):
            raise ValueError("preprocessing_config needs to be a PreprocessingConfig object")
        self._preprocessing_configs.append(preprocessing_config)

    def remove_preprocessing_config(self, preprocessing_config: PreprocessingConfig) ->bool:
        """Remove the first matching preprocessing configuration.

        Args:
            preprocessing_config: Preprocessing configuration to remove.

        Returns:
            True if an entry was removed, otherwise False.

        Raises:
            ValueError: The supplied object is not a PreprocessingConfig.
        """
        if not isinstance(preprocessing_config, PreprocessingConfig):
            raise ValueError("preprocessing_config needs to be a PreprocessingConfig object")
        if preprocessing_config not in self._preprocessing_configs:
            return False
        self._preprocessing_configs.remove(preprocessing_config)
        return True


