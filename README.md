# ANTICOAG-FAERS 2026

**How often do FDA safety reports identify why an oral anticoagulant was used?**

[![Quality checks](https://github.com/ahmedalaqab33-source/ANTICOAG_FAERS_2026/actions/workflows/quality.yml/badge.svg?branch=main)](https://github.com/ahmedalaqab33-source/ANTICOAG_FAERS_2026/actions/workflows/quality.yml)
[![88 quarters](https://img.shields.io/badge/2004–2025-88_quarters-12645e)](manifests/FDA_QUARTER_ARCHIVES.csv)
[![35 automated tests](https://img.shields.io/badge/automated_tests-35-294978)](tests)
[![22 recovered files](https://img.shields.io/badge/recovered_files-22-67449a)](manifests/recovered.csv)

Across **22 years** of FDA AERS/FAERS data, **161,451 of 385,931 primary-suspect report–agent observations (41.83%)** had a missing, unlinked or exclusively noninformative indication under the historical C4 definition. The analysis covers five oral anticoagulants. One report can contribute several agents, so the denominator counts observations rather than individual patients.

[Run the demonstration](#run-the-demonstration) · [Explore the code](#analytical-workflow) · [Ahmed Alaqab’s contributions](#ahmed-alaqabs-contributions) · [Methods](docs/METHODS.md) · [Citation](CITATION.cff)

![Historical C4 percentages by agent. Apixaban 57.79%, warfarin 45.24%, dabigatran 32.23%, edoxaban 29.74%, rivaroxaban 27.88%.](docs/indication-profile.svg)

[Underlying counts](data/aggregated/TABLE03_INDICATION_MISSINGNESS.csv) · [Report flow](results/figure-vectors/Fig4.svg) · [Annual reporting](results/figure-vectors/Fig5.svg) · [Period patterns](results/figure-vectors/Fig7.svg)

**Why the distinction matters.** A report can contain an indication for another drug. Linking by report alone can therefore overstate documentation for the anticoagulant. The workflow matches drug sequences within a report and distinguishes missing links from linked indications that convey little information.

These are documentation patterns. They cannot establish off-label use, inappropriate prescribing, incidence, causality or comparative drug safety.

## Analytical workflow

```mermaid
flowchart TD
  A["88 quarterly extracts · historical inputs"] --> B["Select case versions and apply FDA deletions"]
  B --> C["Normalize names and group report–agent rows"]
  C --> D["Assign suspect role and link indication sequences"]
  D --> E["Classify broad and strict outcomes"]
  E --> F["Historical descriptive aggregates"]
  F --> G["Public aggregate checks · Node.js"]
  E --> H["Restricted exploratory models"]
  S["Generated reports · synthetic only"] --> T["Recovered SQL and Python functions"]
  T --> U["Clustered model, contrasts, CSV and SVG"]
```

| Technical work | Inspect the implementation |
|---|---|
| Python and DuckDB SQL | [Version selection](src/recovered/selection.sql), [role hierarchy and linkage](src/recovered/linkage.sql), [outcome definitions](src/recovered/outcomes.sql) |
| Data harmonization | [Age, sex and country handling](src/recovered/harmonize.py), [configurable identity rules](src/recovered/token_rules.py) |
| Statistical modelling | [Wilson intervals](src/recovered/intervals.py), [cluster-robust logistic regression, marginal standardization and pairwise contrasts](src/recovered/models.py) |
| Sensitivity and numerical checks | [Common support](src/recovered/support.py), [age and temporal interactions](src/recovered/sensitivity.py), [Holm adjustment](src/recovered/multiplicity.py), [independent precision checks](src/recovered/precision.py) |
| Reproducibility | [25 Python tests](tests/test_recovery.py), [10 Node.js tests](tests), [CI](.github/workflows/quality.yml), [integrity snapshot](manifests/public-snapshot.json) |

The [recovery register](manifests/recovered.csv) identifies **47 recovered functions in 19 Python modules and 3 SQL files**. One new configuration helper is excluded from the function count. [Historical scripts](scripts/historical) preserve earlier stages with separate input requirements.

## Run the demonstration

Use Python 3.14 in a fresh virtual environment at the repository root. Choose a new output directory.

```sh
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
python synthetic.py synthetic-output
```

[The driver](synthetic.py) generates artificial reports, runs the SQL transformations, fits a clustered binomial model and computes standardized probabilities and ten pairwise contrasts. Inspect `synthetic.csv`, `synthetic.svg` and `SHA256SUMS` in the output directory. The example uses assigned agents and synthetic groups. It cannot reproduce private study estimates. [Input contract and assumptions](docs/synthetic.md)

### Check the historical aggregates

With Git and Node.js 24, run these commands without installing npm packages.

```sh
node --test
node scripts/reproduce.mjs
node scripts/reconcile-manuscript.mjs
git diff --exit-code HEAD -- results/reproduced
node scripts/snapshot.mjs
```

Review [234 aggregate checks](results/reproduced/aggregate_validation.json) and [45 historical benchmark comparisons](results/reproduced/MANUSCRIPT_RESULT_RECONCILIATION.csv). The comparison covers selected historical values. It does not validate a current manuscript. [Verification guide](docs/verification.md)

## Ahmed Alaqab’s contributions

Ahmed Alaqab is first listed in the [dataset citation](CITATION.cff). The following activities are documented in this repository’s history.

| Area | Evidence |
|---|---|
| Research coordination | [Recorded the analytical milestone and release gates](https://github.com/ahmedalaqab33-source/ANTICOAG_FAERS_2026/commit/172818a91dbf4186d58b4310a34c6395038e40fd), distinguishing the public descriptive work from later exploratory analyses. |
| Scientific methods and analysis | [Documented the methodology](https://github.com/ahmedalaqab33-source/ANTICOAG_FAERS_2026/commit/30a4b7ab84b5219afefeb3b402233f7f9e9eb35e) and [published aggregate analyses and figures](https://github.com/ahmedalaqab33-source/ANTICOAG_FAERS_2026/commit/9a955c29d586ee2ba1a04f1fd20e56fcdc33739f). |
| Research software | [Preserved historical code and reproducibility checks](https://github.com/ahmedalaqab33-source/ANTICOAG_FAERS_2026/commit/9a955c29d586ee2ba1a04f1fd20e56fcdc33739f) with [source provenance](manifests/HISTORICAL_CODE_PROVENANCE.csv). |
| Validation | [Added automated benchmark reconciliation and deterministic output checks](https://github.com/ahmedalaqab33-source/ANTICOAG_FAERS_2026/commit/b86ae50d535dd76862038ce5e5863b97e96cdd82) and [recorded CI evidence](https://github.com/ahmedalaqab33-source/ANTICOAG_FAERS_2026/commit/6d36ccdea497049c8edf93202a0ed3f4dd3874d9). |

[Pull request #1](https://github.com/ahmedalaqab33-source/ANTICOAG_FAERS_2026/pull/1) used AI assistance for code recovery, testing, documentation and repository engineering under Ahmed’s direction. Commit attribution documents repository work. Formal research leadership, individual authorship roles and clinical adjudication require separate confirmation.

## Research status and reuse

This retrospective descriptive study was not prospectively preregistered. Later adjusted analyses are exploratory. Eligible populations can differ across models. Missing-age checks cannot establish a missingness mechanism. [Statistical methods](docs/METHODS.md)

Public checks cover preserved aggregates and synthetic execution. Complete source reconstruction and independent clinical validation remain outstanding. No journal acceptance, DOI or institutional approval is asserted. The historical `SHA256_MANIFEST.csv` describes an earlier tree.

[Data availability](DATA_AVAILABILITY.md) · [Research governance](docs/DATA_GOVERNANCE.md) · [Security](SECURITY.md) · [Contributing](CONTRIBUTING.md) · [Rights](LICENSE)

Cite the dataset using [CITATION.cff](CITATION.cff) and include the exact Git commit for software reuse. The repository grants no general redistribution license.
