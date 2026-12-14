import pandas as pd
from sklearn.model_selection import train_test_split
from backend.ml_engine.datasets.dataset import Dataset
from backend.ml_engine.models.model_config import ModelConfig
from backend.ml_engine.preprocessing.preprocessing_config import PreprocessingConfig



class Experiment:
    """Define a dataset, split, and candidate configurations for a run.

    Attributes:
        dataset: Dataset whose selected column serves as the target.
        name: Experiment display name.
        test_size: Fraction reserved for the holdout.
        random_state: Seed used for splitting.
        models: Configured models, exposed as a copy of the list.
        preprocessing_configs: Configured preprocessing options, exposed as a copy of the list.
    """
    def __init__(self, dataset: Dataset = None,
                 name:str = "",
                 test_size: float=0.2,
                 random_state: int=42,
                 models: list[ModelConfig] | None=None,
                 preprocessing_configs: list[PreprocessingConfig] | None=None,) -> None:
        """Store the dataset, split settings, and optional candidate lists.

        Args:
            dataset: Dataset for this run, or None until it is assigned.
            name: Experiment display name.
            test_size: Fraction reserved for testing.
            random_state: Seed passed to the split function.
            models: Optional list of model configurations.
            preprocessing_configs: Optional list of preprocessing configurations.

        Raises:
            ValueError: A candidate collection or one of its entries is invalid.
        """
        self.dataset = dataset
        self.test_size = test_size
        self.random_state = random_state
        self.name = name
        self.models= models
        self.preprocessing_configs = preprocessing_configs

    def split_data(self) -> list[pd.DataFrame | pd.Series]:
        """Split features and the selected target into training and holdout partitions.

        Returns:
            Training features, test features, training targets, and test targets, in that order.

        Raises:
            ValueError: The dataset or target is missing, or the split size is infeasible.
        """
        if self.dataset is None:
            raise ValueError("No dataset provided")
        X, y = self.dataset.get_features_target()
        return train_test_split(X, y, test_size=self.test_size, random_state=self.random_state)

    @property
    def models(self) -> list[ModelConfig]:
        """Return a shallow copy of the configured model list."""
        return self._models.copy()

    @models.setter
    def models(self, models: list[ModelConfig])->None:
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
    def preprocessing_configs(self, preprocessing_configs: list[PreprocessingConfig])->None:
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


