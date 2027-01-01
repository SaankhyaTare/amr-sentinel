# Dataset Inventory (PREDICT Milestone 1)

This document summarizes the verified public sources of paired bacterial genomes and laboratory antimicrobial susceptibility testing (AST) data evaluated for **AMR Sentinel PREDICT**.

Machine-readable inventory files live in:
- `data/dataset_inventory/dataset_inventory.csv`
- `data/dataset_inventory/dataset_inventory.json`
- `data/dataset_inventory/dataset_sources.md`

## Why paired data matters

To train a model that predicts whether a bacterium is susceptible (`S`), intermediate (`I`), or resistant (`R`) — or predicts its minimum inhibitory concentration (**MIC**, the lowest antibiotic concentration that stops visible growth) — every training row must connect:

1. **An isolate** (a single bacterial strain).
2. **Its genome sequence** (FASTA assembly or sequencing reads).
3. **A specific antibiotic**.
4. **An actual laboratory AST/MIC measurement**.

Without genuine laboratory labels, a machine-learning model is only memorizing computational guesses.

## Verified Candidates

| Dataset | Organism(s) | Genomes | AST / MIC | Status | Recommended Role |
|---|---|---:|---|---|---|
| **Nguyen et al. (2018)** (`PRJNA376414`, `PRJNA386693`, `PRJNA396774`) | *Klebsiella pneumoniae* | 1,668 | 32,705 pairs; 20 antibiotics; BD-Phoenix MICs | `VERIFIED` | **Primary training candidate** |
| **David et al. (2019)** EuSCAPE (`ERP011196`) | *K. pneumoniae sensu stricto* | 1,649 (1,717 total) | 1,518 re-tested with MICs (custom lyophilized plates) | `PARTIALLY_VERIFIED` | **External validation candidate** |
| **NCBI Pathogen Detection AST Browser** | Multi-organism | Live (daily updates) | 505,890+ rows snapshot; MIC + disk diffusion | `VERIFIED` | Multi-organism discovery & augmentation |
| **BV-BRC `genome_amr`** | Multi-organism | 14M+ total (subset w/ AST) | Mixed MIC & S/I/R (`evidence='Laboratory Method'`) | `VERIFIED` | Programmatic retrieval via RQL API |
| **Nguyen et al. (2019)** NARMS (`PRJNA292661`, `PRJNA292666`) | *Salmonella enterica* | 5,278 | Sensititre MICs; 15 antibiotics | `VERIFIED` | Secondary species benchmark |
| **CARD / RGI** | Multi-organism | N/A | **0 laboratory AST rows** | `VERIFIED` | Genomic feature annotation only |
| **PRJNA415530** (local) | *K. pneumoniae* (ST258 clone) | 50 colonies | Table 1 has 19 replicate-level MIC rows | `VERIFIED` | Comparative genomics only (not ML training) |

## Reproducible Metadata Retrieval

Use `scripts/retrieve_dataset_metadata.py` to test queries safely before downloading large files:

```bash
# Dry run: preview the exact BV-BRC laboratory-AST query URL without network access
python scripts/retrieve_dataset_metadata.py \
    --source bvbrc_amr \
    --taxon-id 573 \
    --limit 100 \
    --dry-run

# Dry run: preview an NCBI BioSample antibiogram query for PRJNA376414
python scripts/retrieve_dataset_metadata.py \
    --source ncbi_biosample \
    --bioproject PRJNA376414 \
    --limit 100 \
    --dry-run
```

Every actual download records its UTC timestamp, URL, byte size, and SHA-256 checksum inside `data/real_world/retrieved_metadata/retrieval_log.json` and skips already-downloaded files unless `--overwrite` is passed.

## Next Milestone

**PREDICT Milestone 2 — Dataset Retrieval, Normalization & Genome–Phenotype Matching:**
- Retrieve the actual paired metadata and supplementary MIC tables for **Nguyen et al. (2018)** (and check overlap with `BV-BRC` / `NCBI Pathogen Detection`).
- Implement `amr_sentinel/predict/` schema, validation (including censored MIC preservation such as `<=0.5` and `>64`), and strict genome–phenotype matching reports.
