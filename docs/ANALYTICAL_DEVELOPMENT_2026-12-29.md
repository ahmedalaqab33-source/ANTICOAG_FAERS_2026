# Analytical development and publication readiness — 2026-12-29

## Scope and evidence boundary

This document records the investigator-reported local development milestone. It is not a new analytical release, an independent replication, or a certification of journal readiness. Existing public aggregate artifacts remain unchanged.

## Updated analytical framework

| Component | Local development | Public reproducibility status |
|---|---|---|
| Source engineering | Quarterly harmonization, case-version selection, deletion handling and drug linkage | Historical scripts preserved; end-to-end reconstruction not demonstrated |
| Endpoint | Broad documentation deficiency and strict missing/unlinked definition | Historical broad aggregates available; updated decomposition not released |
| Regression | Exploratory logistic models with common support and robust uncertainty | Selected model functions now available. Restricted outputs withheld |
| Sensitivity | Missing-age diagnostics, complete-case models, temporal interaction and identity-mapping scenarios | Support and formula functions available. Full runs withheld |
| Clinical review | Investigator-reported acceptance of classification framework | Independent sign-off and implementation verification not asserted |
| Publication | Local candidate prepared and undergoing editorial review | Manuscript and submission archive intentionally withheld |

## Interpretation for manuscript development

Describe the unit as a report–agent observation, not a unique patient. Distinguish missing or unlinked indications from linked but noninformative terminology. Explain the common-support restrictions and different eligible populations before comparing models. Treat age-complete analyses as sensitivity analyses, not proof of a missingness mechanism. Report hypothetical alias exclusions as sensitivity scenarios, not actual record removals. Do not interpret documentation differences as causal effects, incidence, inappropriate prescribing or comparative drug safety.

## Publication-linked release checklist

- [ ] Review and deposit actual updated analytical scripts and dependency specifications.
- [ ] Document input schemas, source acquisition and deterministic execution order.
- [ ] Provide permitted aggregate test fixtures and expected outputs.
- [ ] Independently execute the updated workflow and record test evidence.
- [ ] Reconcile manuscript claims, references, author approval and applicable journal requirements.
- [ ] Resolve redistribution rights and release licensing before publishing new artifacts.
- [ ] Create a versioned release and corresponding integrity manifest.

No new unpublished numerical findings, restricted terminology, reviewer correspondence or author information are included here.

## Verified public CI milestone

GitHub Actions run [#7](https://github.com/ahmedalaqab33-source/ANTICOAG_FAERS_2026/actions/runs/52411541920) completed successfully for commit `b86ae50d535dd76862038ce5e5863b97e96cdd82`. This verifies the configured historical aggregate workflow, including manuscript benchmark reconciliation and committed-output comparison. It does not validate the unreleased adjusted analyses or establish full manuscript synchronization. The next release remains gated on actual updated code, permitted outputs and independent execution.
