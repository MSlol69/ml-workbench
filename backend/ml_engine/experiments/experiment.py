from sklearn.model_selection import train_test_split
from backend.ml_engine.datasets.dataset import Dataset

class Experiment:
    def __init__(self, dataset: Dataset = None, name:str = "", test_size: float=0.2, random_state: int=42):
        self.dataset = dataset
        self.test_size = test_size
        self.random_state = random_state
        self.name = name

    def split_data(self):
        if self.dataset is None:
            raise ValueError("No dataset provided")
        X, y = self.dataset.get_features_target()
        return train_test_split(X, y, test_size=self.test_size, random_state=self.random_state)
