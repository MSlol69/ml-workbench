Open:

    - handling fill_value for constant strategy for missing_categorical_values
        -> preprocessing.py, pipeline_builder.py
    - automatic type detection for columns in ExperimentRunner class
    - Detect wether models are compatible with processed data in ExperimentRunner class
    - Do not let the whole Experiment fail, because of one failed combination
    - implement GridSearch
    - Use the logger