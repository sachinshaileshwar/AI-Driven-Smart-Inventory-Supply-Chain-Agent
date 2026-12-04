# Raw Data Directory (`data/raw/`)

This directory is reserved exclusively for immutable, publicly available source datasets.

## Research Data Integrity Principles

1. **Strict Immutability:** Never modify or overwrite files located in this directory. All cleaning, imputation, and feature engineering transformations must output to `data/processed/` or the SQLite database.
2. **License & Redistribution Compliance:**
   - Public datasets (e.g., Kaggle Store Sales, UCI Online Retail II) have specific licensing terms (e.g., CC0, CC BY 4.0, or educational research licenses).
   - Verify that your use complies with the dataset author's terms.
   - Large raw datasets should not be committed to Git version control.
3. **Data Provenance Records:**
   - Whenever a dataset is placed here, record its exact source URL, date of download, license, file hash (SHA-256), and column definitions in `docs/DATASET_DOCUMENTATION.md`.
4. **Current Status:**
   - **No dataset has been downloaded yet.** This placeholder establishes directory structure and integrity safeguards prior to dataset ingestion.
