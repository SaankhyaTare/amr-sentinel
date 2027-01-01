# AMR Sentinel

**Detect | Predict | Track**

An open-source, modular, multi-organism antimicrobial resistance intelligence platform.

AMR Sentinel aims to help researchers analyse bacterial genomes, identify antimicrobial resistance determinants, interpret genomic evidence, and eventually investigate resistance evolution and spread.

> **Development status:** Early development — DETECT is currently implemented as a working prototype. PREDICT and TRACK are planned.

---

## Vision

Antimicrobial resistance (AMR) is a growing global public health challenge.

AMR Sentinel aims to provide an extensible bioinformatics platform for:

- **DETECT:** Identify antimicrobial resistance genes and mutations in bacterial genomes.
- **PREDICT:** Develop genomic antimicrobial susceptibility prediction models using appropriate genomic and phenotypic data.
- **TRACK:** Investigate resistance evolution and changes across bacterial isolates and populations.

The long-term goal is to bring these capabilities together in a reproducible, organism-aware analytical framework.

---

## Current Features

The current DETECT prototype includes:

- Multi-organism identification using reference sequence accessions.
- Genome analysis using Biopython.
- GC content and ambiguous base calculations.
- Genome quality control, including contig count and N50.
- Assembly quality assessment using QUAST.
- QUAST metrics, version tracking, and structured assembly assessment results.
- AMR detection using NCBI AMRFinderPlus.
- Nucleotide FASTA input.
- Optional protein FASTA and GFF annotation inputs.
- Optional AMRFinderPlus extended (`--plus`) mode.
- Configurable AMRFinderPlus thread count.
- Organism-aware AMR interpretation.
- Evidence classification for AMRFinderPlus detection methods.
- Knowledge-base-driven annotations.
- Structured JSON analysis reports.
- SHA-256 input file checksums.
- Software and database version tracking.
- Automated tests using pytest.

---

## Architecture

AMR Sentinel follows a modular Python architecture.

| Module | Responsibility |
|---|---|
| `genome.py` | Genome sequence analysis |
| `qc.py` | Basic genome quality control |
| `assembly_qc.py` | QUAST assembly quality assessment |
| `assembly_interpretation.py` | Aggregate assembly metric interpretation |
| `organism.py` | Organism identification |
| `organism_database.py` | Organism reference mapping |
| `amr.py` | AMRFinderPlus integration |
| `amr_interpretation.py` | Evidence classification and AMR interpretation |
| `report.py` | Structured JSON reports and provenance |
| `main.py` | Interactive analysis pipeline |

### Knowledge Base

The project maintains an organism-aware AMR annotation knowledge base:

`knowledge_base/amr_annotations.json`

It stores information such as:

- Resistance determinant identifiers.
- Resistance mechanisms.
- Descriptions.
- Organism applicability.
- Evidence classifications.
- Interpretation limitations.
- Scientific references.

Annotations are provisional and should not be treated as independently clinically validated interpretations.

---

## Technology Stack

- Python
- Biopython
- NCBI AMRFinderPlus
- QUAST
- JSON
- pytest
- Conda / Bioconda

Planned technologies include Snakemake and machine-learning frameworks.

---

## Installation

### 1. Clone the repository

```bash
git clone https://github.com/SaankhyaTare/amr-sentinel.git

cd amr-sentinel
```

### 2. Create a Conda environment

AMRFinderPlus is an external bioinformatics application and must be installed separately from the Python dependencies.

Using Conda:

```bash
conda create -n amr-sentinel -c conda-forge -c bioconda python=3.12 biopython ncbi-amrfinderplus pytest
```

Activate the environment:

```bash
conda activate amr-sentinel
```

### 3. Install Python dependencies

For normal usage:

```bash
pip install -r requirements.txt
```

For development and testing:

```bash
pip install -r requirements-dev.txt
```

### 4. Initialize the AMRFinderPlus database

```bash
amrfinder_update
```

Check the installation:

```bash
amrfinder --database_version
```

### 5. Install QUAST

QUAST is used for genome assembly quality assessment.

To avoid potential Python dependency conflicts with AMRFinderPlus, QUAST can be installed in a separate Conda environment.

Create the environment:

```bash
conda create -n quast -c conda-forge -c bioconda python=3.11 quast
```

Verify the installation:

```bash
conda run -n quast quast.py --version
```

AMR Sentinel automatically checks common Conda environment locations for QUAST. It can also use a QUAST executable available through the active environment's PATH.

---

## Usage

Run AMR Sentinel from the repository root:

```bash
python -m amr_sentinel.main
```

The interactive pipeline requests:

1. Nucleotide FASTA file.
2. Optional protein FASTA file.
3. Optional GFF annotation file.
4. Optional annotation format, when applicable.
5. Optional AMRFinderPlus extended mode.
6. Number of AMRFinderPlus threads.

### Example

```text
===================================
          AMR SENTINEL
      Detect | Predict | Track
===================================

Enter the path to your nucleotide FASTA file:
data/klebsiella_pneumoniae.fasta

Enter protein FASTA path (press Enter to skip):

Enter GFF annotation path (press Enter to skip):

Enable AMRFinderPlus --plus mode? (y/N): n

Number of AMRFinderPlus threads (default 4):
```

The pipeline performs six stages:

1. Organism identification.
2. Genome analysis.
3. Basic genome quality control.
4. QUAST assembly quality assessment.
5. AMR detection and interpretation using AMRFinderPlus.
6. Structured JSON report generation.

---

## Example Analysis

Example results from a *Klebsiella pneumoniae* reference genome:

| Metric | Result |
|---|---:|
| Genome length | 5,315,120 bp |
| GC content | 57.48% |
| Contigs | 1 |
| N50 | 5,315,120 bp |
| AMR findings | 5 |

Example detected determinants:

- `blaSHV-11`
- `gyrA_S83Y`
- `oqxA`
- `oqxB`
- `fosA`

Each finding is accompanied by its detection method, interpretation, and relevant limitations.

Example QUAST assembly metrics:

| Metric | Result |
|---|---:|
| QUAST version | 5.2.0 |
| Contigs | 1 |
| Total assembly length | 5,315,120 bp |
| Largest contig | 5,315,120 bp |
| N50 | 5,315,120 bp |
| N90 | 5,315,120 bp |
| GC content | 57.48% |
| Ambiguous bases per 100 kbp | 0.00 |

These results demonstrate genomic determinant detection and assembly assessment, not a validated clinical antimicrobial susceptibility prediction.

---

## Local report viewer

Launch the local workspace with
`python -m amr_sentinel.viewer`. Import and search reports, compare aggregate
metrics, export summaries and optionally remember local history. See
[viewer documentation](docs/report_viewer.md) for options and limitations.

## Reports and Reproducibility

AMR Sentinel generates structured JSON reports in the `reports/` directory.

Reports contain:

- Organism identification.
- Genome analysis results.
- Basic quality control metrics.
- QUAST assembly quality metrics.
- QUAST software version and execution status.
- Aggregate assembly interpretation, including metric issues and limitations.
- AMRFinderPlus findings.
- Evidence-aware interpretations.
- AMR Sentinel version.
- Report schema version.
- UTC analysis timestamp.
- Input file SHA-256 checksum.
- AMRFinderPlus software and database versions.
- Analysis configuration and input files.
- Knowledge base version.

This provenance information helps make analyses traceable and reproducible.

Report schema 1.3 adds `assembly_interpretation`. The CLI applies no default
review thresholds. API callers can supply study-specific thresholds through
`save_report(..., assembly_thresholds=...)`. See
[assembly interpretation](docs/assembly_interpretation.md) for details.

Validate report structure and provenance with
`python -m amr_sentinel.report_validation path/to/report.json`.
See [report validation](docs/report_validation.md) for supported schemas
and exit codes.

---

## Scientific Limitations

AMR Sentinel is an early-stage research prototype.

Important considerations:

- Detection of an AMR gene does not automatically establish clinical resistance.
- Gene expression, genetic context, mutations, and other biological factors can influence resistance.
- Partial sequence matches may reflect incomplete assemblies.
- Exact sequence matches do not independently establish gene functionality or expression.
- Resistance interpretation must account for organism-specific biology.
- QUAST assembly statistics assess assembly characteristics but do not independently establish assembly correctness or biological validity.
- Reference-based assembly evaluation requires an appropriate reference genome.
- Clinical susceptibility predictions require appropriate validation against phenotypic antimicrobial susceptibility testing data.

AMR Sentinel is not intended for clinical diagnostic use.

---

## Development Roadmap

### DETECT — In Progress

- [x] Genome analysis.
- [x] Genome quality control.
- [x] QUAST assembly quality assessment.
- [x] Organism identification.
- [x] AMRFinderPlus integration.
- [x] Organism-aware interpretation.
- [x] Evidence classification.
- [x] Knowledge base.
- [x] Reproducible JSON reports.
- [ ] Expand organism coverage.
- [ ] Expand and curate resistance annotations.
- [ ] Improve validation using additional reference datasets.

### PREDICT — Planned

- [ ] Integrate genomic and phenotypic AST datasets.
- [ ] Develop organism-specific susceptibility prediction models.
- [ ] Evaluate models using appropriate lineage-aware validation.
- [ ] Report prediction confidence and limitations.

### TRACK — Planned

- [ ] Investigate longitudinal resistance changes.
- [ ] Compare resistance determinants across isolates.
- [ ] Explore genomic epidemiology and population-level resistance patterns.
- [ ] Incorporate appropriate evolutionary and phylogenetic analyses.

---

## Testing

See [PREDICT architecture audit](docs/predict_architecture.md) and [development log](docs/PREDICT_DEVELOPMENT_LOG.md) for current scope.

See [development checks](docs/development.md) and [research interpretation](docs/research_interpretation.md).

Run the automated test suite from the repository root:

```bash
python -m pytest -q
```

---

## License

This project is licensed under the MIT License. See `LICENSE` for details.