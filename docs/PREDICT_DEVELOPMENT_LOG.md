# PREDICT development log

## Review at commit a01700b

- Confirmed the local checkout and GitHub-tracking branch were on `main`.
- The existing untracked `scripts/batch_amr_analysis.py` was preserved.
- The baseline was 123 passing Python tests and 5 passing JavaScript tests.
- Reviewed the report schema, validator, local viewer, CI configuration and
  existing research limitations documentation.

## Reporting safety work

- Added strict JSON decoding for report files and local viewer uploads.
- Rejected duplicate object keys, non-finite numbers and excessive nesting.
- Added synthetic regression tests for malformed inputs.

## Milestones 1–5 (pushed at commit 3f60983)

- Built verified genome–phenotype dataset inventory (`data/dataset_inventory/`).
- Confirmed Pitt et al. (2018/2019, `PMC6376851`) Table 1 reports replicate-level broth microdilution MICs for `PRJNA415530`, while keeping `PRJNA415530` strictly for comparative genomics due to single clonal ST258 background and replicate-vs-colony granularity mismatch.
- Built `amr_sentinel/predict/` (`schemas.py`, `validation.py`, `matching.py`, `dataset.py`, `features.py`, `splits.py`, `evaluation.py`, `registry.py`, `inference.py`).
- Hardened BV-BRC normalization for duplicated censoring operators (`<=` + `<=1`), combination-drug ratios (`>2/38`), and disk diffusion (`mm`).
- Retrieved 45/45 real matched *Klebsiella pneumoniae* + `meropenem` laboratory-AST genomes from BV-BRC (`S=21`, `R=24`, 17 distinct BioProjects, 43/45 with MLST) and extracted AMRFinderPlus features via existing DETECT code (`0` failures).
- Initial single-split baseline (`seed=42`, `p=114`, `n_train=37`, `n_test=8` all `R`) exposed `p > n` overfitting (`1.0` train vs `0.5` test) and unseen-group class collapse.

## Milestone 6 (in progress)

- Fixed duplicate-vs-conflict bug in `amr_sentinel/predict/validation.py`: differing MIC/phenotype rows for the same `(isolate_id, genome_accession, antibiotic, ast_method)` are now preserved through Pass 1 and explicitly flagged as `conflicting_ast_measurement` instead of silently dropped as `duplicate_observation`.
- Added `grouped_kfold_splits()` (`splits.py`), pure-Python `compute_auroc()` and `compute_auprc()` (`evaluation.py`), and `--antibiotic` filtering (`scripts/retrieve_dataset_metadata.py`).
- Ran 5-fold BioProject-grouped CV on the 45-genome *K. pneumoniae* + `meropenem` cohort (zero group overlap across folds, vocabulary fit strictly inside each training fold):
  - Pooled out-of-fold (`n=45`, `R=24`, `S=21`): **Accuracy = `0.644`**, **Sensitivity = `0.750`**, **Specificity = `0.524`**, **Precision = `0.643`**, **F1 = `0.692`**, **Balanced accuracy = `0.637`**, **MCC = `0.282`**, **AUROC = `0.677`**, **AUPRC = `0.680`**.
  - Confusion matrix: `tp=18, tn=11, fp=10, fn=6`.
  - Descriptive full-cohort weights recovered known carbapenem-resistance markers (`ompK36_D135DGD`, `blaKPC-3`, `blaNDM-1`, co-located `ble`) alongside clonal MDR confounders (`gyrA_S83I`, `parC_S80I`, `sul2`).
  - Fold 2 held out one large BioProject (`n_val=23`, `n_train=22`, `val_auroc=0.576`), highlighting sensitivity to small sample size and uneven BioProject sizes.
- Downloaded a targeted 500-row *K. pneumoniae* + `meropenem` laboratory-AST snapshot from BV-BRC (`151,355` bytes, SHA-256 `9de267fe...8b9038c`) to assess scaling the cohort.

## Scientific limitations

These exploratory results are not clinically validated and use uncalibrated logistic scores. Small `n`, `p > n` feature dimensionality, and clonal co-selection remain key limitations until the cohort is scaled up and externally validated.
