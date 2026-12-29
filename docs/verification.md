# Reproduction and interpretation

```mermaid
flowchart LR
  A[Quarterly archives] --> B[Version selection and deletions]
  B --> C[Agent linkage and role assignment]
  C --> D[Indication classification]
  D --> E[Released descriptive aggregates]
  E --> F[Node reconciliation]
  D --> G[Local exploratory models]
```

The aggregate job checks E to F. The [synthetic job](synthetic.md) uses generated inputs and verifies the README chart and recovery register with `python scripts/verify-portfolio.py`. From a clean checkout with Git and Node 24,
run these commands in order. No package installation is required.

```sh
node --test
node scripts/reproduce.mjs
node scripts/reconcile-manuscript.mjs
git diff --exit-code -- results/reproduced
node scripts/snapshot.mjs
```

The first command includes synthetic invalid inputs. The next two rebuild
aggregate checks and compare historical benchmarks. They cannot verify a
later private manuscript. The final command checks tracked bytes against
the current snapshot, excluding the manifest itself. Stage reviewed paths,
run `node scripts/snapshot.mjs --write`, inspect the hash changes and stage
the manifest separately. The original manifest is historical. Neither
hashes nor pattern checks establish permission to redistribute. Review
every diff for identifiers, licensed terms, secrets and unpublished content.

## Reading the evidence

The unit is a report–agent observation. Patient counts and incidence cannot
be inferred from these reports without patient linkage and exposure denominators.
Missing or noninformative indications establish neither inappropriate
prescribing nor off-label use. Exploratory adjusted associations cannot
establish causation. Changes in common support can change the target
population across models. Missing-age analyses cannot identify the
missingness mechanism. Hypothetical identity exclusions describe scenarios,
not records removed from the analysis. Current regulatory evidence alone
cannot establish historical identity. Investigator acceptance does not
constitute independent external validation.
