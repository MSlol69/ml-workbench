from sklearn.model_selection import train_test_split
from backend.ml_engine.datasets.dataset import Dataset
from backend.ml_engine.models.model_config import ModelConfig

class Experiment:
    def __init__(self, dataset: Dataset = None, name:str = "", test_size: float=0.2, random_state: int=42, models: list[ModelConfig] | None=None):
        self.dataset = dataset
        self.test_size = test_size
        self.random_state = random_state
        self.name = name
        self.models = models

    def split_data(self):
        if self.dataset is None:
            raise ValueError("No dataset provided")
        X, y = self.dataset.get_features_target()
        return train_test_split(X, y, test_size=self.test_size, random_state=self.random_state)

    @property
    def models(self) -> list[ModelConfig]:
        return self._models.copy()

    @models.setter
    def models(self, models: list[ModelConfig]):
        if models is None:
            models = []
        if not isinstance(models, list):
            raise ValueError("Models must be a list")
        for model in models:
            if not isinstance(model, ModelConfig):
                raise ValueError("Model needs to be a ModelConfig object")
        self._models = models.copy()

    def add_model(self, model: ModelConfig)->None:
        if not isinstance(model, ModelConfig):
            raise ValueError("Model needs to be a ModelConfig object")
        self._models.append(model)

    def remove_model(self, model: ModelConfig) -> bool:
        if not isinstance(model, ModelConfig):
            raise ValueError("Model needs to be a ModelConfig object")
        if model not in self._models:
            return False
        self._models.remove(model)
        return True

