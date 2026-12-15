from sklearn.base import BaseEstimator, is_classifier, is_regressor


class ModelConfig:
    """Associate a display name with a classifier or regressor.

    Attributes:
        name: Optional display name for comparisons.
        model: Estimator to clone when building a candidate pipeline.
    """
    def __init__(self, model: BaseEstimator, name: str | None = None) -> None:
        """Validate the estimator and store its display name.

        Args:
            model: A scikit-learn classifier or regressor instance.
            name: Optional display name.

        Raises:
            ValueError: The estimator is invalid or has an unsupported task type.
        """
        self.model = model
        self.name = name

    @property
    def model(self) -> BaseEstimator:
        """Return the configured scikit-learn estimator."""
        return self._model
    @model.setter
    def model(self, model: BaseEstimator) -> None:
        """Replace the estimator with a supported classifier or regressor.

        Args:
            model: Estimator instance to store.

        Raises:
            ValueError: The object is not a scikit-learn classifier or regressor.
        """
        if not isinstance(model, BaseEstimator):
            raise ValueError("Model must be a scikit-learn estimator")
        if not is_classifier(model) and not is_regressor(model):
            raise ValueError("Model needs to be a classifier or regressor")
        self._model = model
