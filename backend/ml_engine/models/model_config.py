from sklearn.base import BaseEstimator, is_classifier, is_regressor


class ModelConfig:
    def __init__(self, model: BaseEstimator, name:str = None):
        self.model = model
        self.name = name

    @property
    def model(self) -> BaseEstimator:
        return self._model
    @model.setter
    def model(self, model: BaseEstimator):
        if not isinstance(model, BaseEstimator):
            raise ValueError("Model must be a scikit-learn estimator")
        if not is_classifier(model) and not is_regressor(model):
            raise ValueError("Model needs to be a classifier or regressor")
        self._model = model
