# ANTICOAG-FAERS 2026

**Drug-Specific Indication Missingness and Longitudinal Reporting Patterns of Oral Anticoagulants: A Large-Scale FAERS Pharmacovigilance Study**

This repository preserves descriptive pharmacovigilance outputs from FDA AERS/FAERS quarterly extracts for 2004–2025. It provides aggregate validation, historical engineering code and publication figures for warfarin, apixaban, rivaroxaban, dabigatran and edoxaban.

## Research development update — 29 December 2026

**Status: analytical development completed for the current study scope; manuscript undergoing final scientific and editorial review.**

The subsequent local research workflow extends the historical descriptive release with:

- Explicit separation of missing or unlinked indications from linked noninformative indication documentation.
- Exploratory adjusted regression with common-support restrictions, robust uncertainty estimates and multiplicity control.
- Missing-age diagnostics, complete-case sensitivity analyses and temporal heterogeneity assessment.
- Drug-identity provenance review, alternative mapping sensitivity analyses and immutable-source verification.
- Investigator review of the indication classification framework and preparation of a publication candidate.

These developments are documented here as a project-status update, not as a claim that the new analytical code or outputs are already available in this repository. The existing public aggregate reproduction commands retain their original scope.

### Scientific interpretation

The endpoint measures indication documentation completeness, not prescribing appropriateness, off-label use, adverse-event incidence or causal comparative safety. Adjusted associations are exploratory; differences in missing covariates and common support constrain interpretation. Historical archive equivalence and complete independent raw-data reconstruction have not been established.

### Publication and reproducibility roadmap

Before a publication-linked release, reconcile the final manuscript and references, confirm author approval and applicable journal and institutional requirements, review code and data redistribution permissions, and deposit a versioned, tested analytical workflow with environment specifications and provenance manifests. Unpublished manuscript files, new numerical results, internal reviewer correspondence and submission archives are intentionally excluded from this update.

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

## Current analytical development

See the [29 December 2026 analytical development and publication roadmap](docs/ANALYTICAL_DEVELOPMENT_2026-12-29.md) for the distinction between local research progress and publicly reproducible artifacts.

## Verification boundary

[Run the aggregate checks and interpret their scope](docs/verification.md).
The original SHA256_MANIFEST.csv describes an earlier snapshot. Use
`node scripts/snapshot.mjs` for the current tracked tree.

## Run the recovered analytical functions

The [synthetic demonstration](docs/synthetic.md) exercises selected historical SQL
and Python functions using fabricated records. It fits an exploratory model,
computes contrasts, and produces a labeled CSV, SVG and SHA-256 list.
Use Python 3.14 in a fresh virtual environment from the repository root.

```sh
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
python synthetic.py synthetic-output
```

[Source map](manifests/recovered.csv) · [Statistical scope](docs/METHODS.md).
Earlier milestone descriptions refer to the repository at their respective dates.
No restricted-data fit or manuscript verification is performed by this example.
