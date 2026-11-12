import pandas as pd
from common.logger import get_logger

logger = get_logger(__name__)


class Dataset:
    def __init__(self, file, name: str):

        #name of dataset
        self.name = name
        #dataframe
        self.data = self._csv_to_data()
        #data column names
        self.columns = self.data.columns.tolist()
        #will be set through set_y_label() by user
        self.y_label = None

    #convert the raw file to a dataframe
    def _csv_to_data(self)->pd.DataFrame:
        return pd.read_csv(self.file)

    #setting y_label
    def set_y_label(self, y_label: str)->None:
        if y_label in self.columns:
            raise ValueError(f"Column '{y_label}' does not exist")
        self.y_label = y_label

