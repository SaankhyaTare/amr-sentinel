# Dataset Sources — PREDICT Milestone 1

**Verified date:** 2027-01-01  
**Scientific rule:** Never fabricate AST/MIC labels, never convert antibiotic treatment exposure into S/I/R labels, and never treat resistance gene databases (like CARD) as measured laboratory phenotypes.

## Quick Recommendation

| Role | Dataset | Why |
|---|---|---|
| **Primary training candidate** | **Nguyen et al. (2018)** *K. pneumoniae* (`PRJNA376414`, `PRJNA386693`, `PRJNA396774`) | 1,668 clinical genomes, 32,705 BD-Phoenix broth microdilution MIC pairs across 20 antibiotics. |
| **External validation candidate** | **David et al. (2019)** EuSCAPE *K. pneumoniae* (`ERP011196`) | Independent European hospital cohort (1,649 *K. pneumoniae sensu stricto*; 1,518 re-tested MICs). |
| **Live programmatic discovery** | **BV-BRC `genome_amr` API** & **NCBI Pathogen Detection AST Browser** | Broad multi-organism coverage with BioSample/`genome_id` linkage; requires filtering (`evidence='Laboratory Method'`) and deduplication. |
| **Secondary species benchmark** | **Nguyen et al. (2019)** *Salmonella* NARMS (`PRJNA292661`, `PRJNA292666`) | 5,278 genomes with Sensititre broth microdilution MICs across 15 antibiotics. |
| **Feature annotation only** | **CARD / RGI** | Ontology and resistance-determinant detection — **zero** measured AST labels. |
| **Comparative genomics only** | **PRJNA415530** (existing local dataset) | Single clonal ST258 isolate (`20_GR_12`) passaged in vitro; **not** suitable for generalizable ML training. |

## Important Finding on Existing Dataset `PRJNA415530`

Earlier project notes assumed no AST/MIC measurements existed for `PRJNA415530`. Inspection of the original paper — **Pitt et al. (2018/2019), *Journal of Antimicrobial Chemotherapy* 74(3):582–593 (`PMC6376851`, `doi:10.1093/jac/dky458`)** — shows that **Table 1 does report broth microdilution MICs** (CLSI M07/M100; EUCAST v8.0 for tigecycline) for 15 antibiotics (`CST`, `PMB`, `OctC4`, `AMX`, `ATM`, `FEP`, `CRO`, `CHL`, `CIP`, `GEN`, `MEM`, `PIP`, `TET`, `TGC`, `TMP`).

However, **`PRJNA415530` is still NOT suitable for supervised AMR prediction model training**:
1. **Granularity mismatch:** Table 1 lists MICs for 19 replicate-level rows (Initial + 6 `CST` + 6 `PMB` + 6 `OctC4`), whereas the 50 genome assemblies come from 4 colonies per replicate (for 4 of 6 replicates per group) plus 2 parental colonies.
2. **Single clonal background:** All 50 genomes descend from one XDR ST258 clinical isolate (`20_GR_12`) passaged in vitro for 20 days. A model trained on this dataset would memorize clonal lineage noise rather than learn generalizable resistance mechanisms.
3. **Never substitute treatment groups:** `CST`, `PMB`, and `OctC4` are experimental exposure groups, not universal S/I/R labels.

Keep `data/real_world/prjna415530/` for **comparative genomics**, **mutation exploration**, and **testing the DETECT feature-extraction pipeline**.

## Primary Source Links

- **NCBI Pathogen Detection AST Browser:** https://www.ncbi.nlm.nih.gov/pathogens/ast/
- **NCBI AST Browser Documentation:** https://www.ncbi.nlm.nih.gov/pathogens/docs/ast/
- **NCBI Datasets v2 Documentation:** https://www.ncbi.nlm.nih.gov/datasets/docs/v2/
- **BV-BRC Portal:** https://www.bv-brc.org/
- **BV-BRC `genome_amr` API:** https://www.bv-brc.org/api/genome_amr/
- **BV-BRC FTP Bulk AMR Table:** `ftp://ftp.bvbrc.org/RELEASE_NOTES/PATRIC_genomes_AMR.txt`
- **CARD / RGI:** https://card.mcmaster.ca/analyze/rgi (commercial use restricted by McMaster University license)
- **Nguyen et al. (2018) *K. pneumoniae*:** https://www.researchgate.net/publication/322403073_Developing_an_in_silico_minimum_inhibitory_concentration_panel_test_for_Klebsiella_pneumoniae (`PRJNA376414`, `PRJNA386693`, `PRJNA396774`)
- **David et al. (2019) EuSCAPE *K. pneumoniae*:** https://pmc.ncbi.nlm.nih.gov/articles/PMC7244338/ (`ERP011196`)
- **Nguyen et al. (2019) *Salmonella* NARMS:** https://journals.asm.org/doi/10.1128/jcm.01260-18 (`PRJNA292661`, `PRJNA292666`)
- **Pitt et al. (2018/2019) `PRJNA415530`:** https://pmc.ncbi.nlm.nih.gov/articles/PMC6376851/
