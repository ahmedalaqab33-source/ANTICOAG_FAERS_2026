# Methods and analytical units

The study is a retrospective descriptive analysis selected after historical outputs were available. It was not prospectively preregistered. DEMO case versions were selected using the documented historical priority rules, then FDA-deleted case identifiers were excluded. DRUG and INDI records were linked by archive quarter, report identifier and drug sequence. Multiple rows for the same agent and report were collapsed using the role hierarchy PS, SS, I, C and unknown.

The historical C4 rule classifies missing, unlinked or exclusively noninformative indications as effectively missing. The historical excluded groups were I0, I5 and I8. Multiple informative domains were not automatically missing. The complete term-level terminology is excluded from distribution. Candidate matches and clinical validity require specialist review.

The denominator is the number of primary-suspect report–agent units. Percentages equal 100 times C4 divided by PS. Pooled percentages sum counts before division. Annual groupings use archive-quarter year. Missing strata must remain unavailable. Small strata are flagged in the period file.

## Recovered exploratory routines

The R6A binomial model uses a logit link, a warfarin reference and cluster
covariance by quarter and report key with finite-sample correction. Period,
sex and region enter when variable. The single-stratum demonstration exercises
agent contrasts only. R5B separately constructs age and interaction formulas.
The R4 age bands and country labels are historical. Do not substitute those
bands for the R5B categorical reference or use the historical region mapping
as a corrected regulatory crosswalk.

R5B common periods require every agent, at least 100 records per agent,
at least ten events by default and ten non-events. Standardization uses a
different criterion of at least ten observations per agent per joint stratum.
Pooled stratum weights average predicted probabilities. Model covariance
propagates through gradients to probability differences. Holm correction
operates on log probabilities within each contrast family. The descriptive
Wilson intervals do not adjust for clustering. These analyses cannot establish
causal effects, incidence or appropriateness of prescribing.
