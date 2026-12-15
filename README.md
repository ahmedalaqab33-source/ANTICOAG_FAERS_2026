# ANTICOAG-FAERS 2026

**Drug-Specific Indication Missingness and Longitudinal Reporting Patterns of Oral Anticoagulants: A Large-Scale FAERS Pharmacovigilance Study**

This repository preserves descriptive pharmacovigilance outputs from FDA AERS/FAERS quarterly extracts for 2004–2025. It provides aggregate validation, historical engineering code and publication figures for warfarin, apixaban, rivaroxaban, dabigatran and edoxaban.

## Principal findings

The preserved aggregates contain 770,803 distinct report keys and 786,570 report–agent units. Among 385,931 primary-suspect units, 161,451 (41.83%) meet the historical C4 rule. A report can contribute to multiple agents.

| Agent | Primary-suspect units | C4 units |
|---|---:|---:|
| Apixaban | 144,765 | 83,664 |
| Warfarin | 43,237 | 19,559 |
| Dabigatran | 67,165 | 21,644 |
| Edoxaban | 7,105 | 2,113 |
| Rivaroxaban | 123,659 | 34,471 |

## Workflow

```mermaid
flowchart TD
  A["FDA quarterly extracts"] --> B["Historical ingestion and harmonization"]
  B --> C["Version selection and deletion handling"]
  C --> D["Drug normalization and report–agent linkage"]
  D --> E["Primary-suspect selection and C4 classification"]
  E --> F["Descriptive aggregates"]
  F --> G["Tables, figures and release validation"]
```

## Reproduce aggregate checks

Install Node.js 20 or later. From the repository root run

```sh
node --test
node scripts/reproduce.mjs
node scripts/reconcile-manuscript.mjs
```

The scripts write reports under `results/reproduced`. The 234 aggregate checks and 45 manuscript benchmark checks validate the preserved inputs. They do not reconstruct individual reports. See [reproducibility](docs/REPRODUCIBILITY.md).

## Repository guide

| Location | Contents |
|---|---|
| data/aggregated | Preserved descriptive inputs |
| src and tests | Aggregate validation and unit tests |
| scripts/historical | Original historical code, including step 01 engineering |
| results/figure-vectors | Seven manuscript figures in SVG |
| results/figures | Selected historical PNG exports |
| docs and manifests | Methods, provenance, governance and checksums |

## Interpretation and governance

C4 covers missing or unlinked indications and linked indications containing only noninformative groups under the historical mapping. Non-C4 does not establish clinical correctness. Annual grouping uses archive-quarter year. Unobserved strata remain unavailable. Spontaneous reports lack exposure denominators and cannot establish incidence or causal comparative risk.

Historical code requires separately obtained source data and licensed resources. The complete raw-data reconstruction has not been demonstrated in this release. Clinical adjudication and institutional determinations remain subject to author confirmation. No confirmatory safety analysis is included.

See [data availability](DATA_AVAILABILITY.md) and [license review](docs/LICENSE_REVIEW.md). No open-source license is granted by this repository. Cite the author list in [CITATION.cff](CITATION.cff). No publication DOI is asserted.
