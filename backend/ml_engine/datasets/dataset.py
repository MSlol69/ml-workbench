import pandas as pd
from common.logger import get_logger

logger = get_logger(__name__)


class Dataset:
    def __init__(self, file, name: str):

        #name of dataset
        self.name = name
        #dataframe
        self.data = pd.read_csv(file)
        #data column names
        self.columns = self.data.columns.tolist()
        #will be set through set_y_label() by user
        self.y_label = None

    #setting y_label
    def set_y_label(self, y_label: str)->None:
        if y_label not in self.columns:
            raise ValueError(f"Column '{y_label}' does not exist")
        self.y_label = y_label

    def get_features_target(self) -> tuple[pd.DataFrame, pd.Series]:
        if self.y_label is None:
            raise ValueError(f"No y_label selected.")
        y = self.data[self.y_label]
        X = self.data.drop(columns=[self.y_label])
        return X, y

