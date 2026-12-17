# Experiment usage and exports

Start the local workbench and follow the [classification or regression walkthrough](../README.MD#usage) using the supplied synthetic CSV. Select **Slate** in **Settings** to match the README captures.

## Choose a validation strategy

- **Holdout only** fits each candidate once on the training partition. Its training scores describe the samples the model has already seen.
- **Cross-validation** compares candidates on repeated training and validation folds within the training partition. The app defaults to five shuffled folds with CV seed 42. The default score is macro F1 for classification (higher is better) and RMSE for regression (lower is better). Use fewer folds for the tiny demo dataset.
- **Grid search** requires cross-validation. Set values in the model's grid editor, or generate a numeric range with an exclusive stop. Training shows the number of planned fits, which depends on the number of folds and parameter combinations. Validation curves hold the other searched parameters at their winning values and show scores and fold variation.

Choose the candidate settings using training data and validation scores. The fitted pipeline is refitted on all training samples after cross-validation. **Run final test** evaluates the retained fits on separate test samples and locks the configuration. **Duplicate & Edit** copies the settings to a new draft. Tuning repeatedly against the same held-out rows weakens the value of the test as an independent estimate.

## Reuse exported artifacts

In **Results**, select a successful candidate in **Individual result**. Each download corresponds to its fitted state and configuration.

| Download | Contents and inputs |
| --- | --- |
| Pipeline | ZIP with a fitted pipeline that predicts from the ordered raw columns and dtypes recorded in the metadata. |
| Model | ZIP with the fitted estimator. Supply the transformed representation used during training, or the raw feature frame for a raw-input candidate. |
| Preprocessing | ZIP with the fitted transformer for the ordered raw feature frame. Raw-input candidates export an identity transformer. |
| Configuration | Versioned JSON with resolved settings, feature schema, and evaluation metadata. It contains no learned state. |

Extract a trusted ZIP and run Python from the extracted directory. Use the Python and dependency versions in the bundle and keep any bundled runtime module importable. The API can be stopped after downloading. The following example matches the regression walkthrough that uses only the integer `items` feature. Check your export's schema before substituting a different pipeline.

```python
import pandas as pd
from joblib import load

raw = pd.DataFrame({"items": pd.Series([2, 5], dtype="int64")})
pipeline = load("artifact.joblib")
predictions = pipeline.predict(raw)
```

If you download the model and preprocessing separately, use both bundles from the same result and transform the raw frame before passing it to the estimator. See the bundled instructions for import paths and the expected representation.

**Load Joblib files and bundled Python modules only from trusted sources.** Joblib uses pickle-based serialization, which can execute code when loaded. Fitted objects can retain training samples, especially nearest-neighbor estimators. Exports omit raw CSV contents and prediction arrays from metadata. Deleting the experiment, deleting a referenced dataset with confirmation, or restarting the API makes future downloads unavailable. Saved downloads remain on disk.

## CSV and local setup details

Use a comma-delimited UTF-8 CSV with a header and at least one data row. Defaults include 10 MiB per file, 100,000 rows, 100 columns, and 1,000,000 cells. The preview shows source text before dtype inference. See the [configurable limits](architecture.md#configurable-local-budgets) for storage, training, and export budgets.

`npm run build` writes static assets to `frontend/dist/`. Serving the build requires an HTML fallback for routed pages and a same-origin `/api` proxy to FastAPI. The [architecture](architecture.md#api-boundaries) lists the API contracts.
