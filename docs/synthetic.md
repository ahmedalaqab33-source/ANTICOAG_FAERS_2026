# Synthetic analysis

```mermaid
flowchart LR
  A[Generated dollar-delimited headers] --> B[Select versions and flag deletions]
  B --> C[Group drug rows and assign role]
  C --> D[Link indications by sequence]
  D --> E[Broad and strict indicators]
  E --> F[Wilson intervals and clustered GLM]
  F --> G[Standardization and contrasts]
  G --> H[CSV and SVG with checksums]
```

Run the README commands in a clean Python 3.14 environment. Check dependencies
with `python -m pip check`. Choose a new output directory for each run.
The integration test compares two output manifests in one environment.
Dependency pins cover direct packages. Cross-platform byte identity is untested.

The illustrative header has rid, caseid, caseversion and agent. Every input
row represents one artificial report header. Generated drug and indication
relations add repeated roles, two agents, unmatched sequences and flagged
cases. The fixture deliberately supplies assigned agents. It does not parse
actual quarterly archives. The SQL consumes prepared tables in an in-memory
DuckDB connection. Its input contract is executable in synthetic.py.

Selection and outcome expressions retain their historical definitions.
The linkage projection retains role, linkage and indication status while
omitting downstream disease flags. The synthetic adapter uses I0, I5 and I8
for the three noninformative groups, and one-letter domain labels.
Only opaque codes are distributed. Historical arrow lambdas use current
DuckDB syntax. The R4 outcome expressions run in a new view. No licensed
dictionary is embedded. Token adjudication takes caller-provided configuration.
The original Python function bodies are preserved. The surrounding imports,
result lists and example driver are new. Clear module state between runs
and isolate concurrent tasks in separate processes.

Read synthetic.csv for counts, Wilson limits and standardized probabilities.
The SVG shows synthetic probabilities. No displayed value estimates a study
result. Check SHA256SUMS against the two output files. The historical scripts
and the current demonstration describe different execution scopes.

## Supporting checks

The unit suite also exercises the original worksheet header checks, column
contract, document-part digests and archive verifier on synthetic objects.
The archive helper assumes small trusted inputs with a historical CSV manifest.
Do not use it as a security boundary for untrusted uploads. The schema helper
expects a caller-owned connection. All tests use memory or temporary directories.
