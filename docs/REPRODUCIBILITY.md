# Reproducibility

The supported mode reads preserved aggregate CSVs and checks role nesting, keys, year bounds, counts, percentages and selected reconciliation rules. It does not independently reconstruct reports or regenerate figures. Run node --test and node scripts/reproduce.mjs from the repository root.

The historical Python script in scripts/historical/MASTER_RESULTS_R2.py generated R2 outputs from MASTER01 v1.6. It requires the original 338-entry source package and its figure-data files, a separate empty output directory, and the dependencies in GRAPHICS_REQUIREMENTS.txt. Its command-line arguments are the source root and output directory. Review the script and verify the source manifest before execution. The original reported environment was Windows 11 and Python 3.14.7. The historical script was preserved for provenance and was not rerun in this release.

Full raw-data reconstruction requires the original ingestion, identity, linkage and classification environment. The release does not provide a validated end-to-end raw runner. Original figure scripts for R03/R04 were not recovered in the historical assessment. R2 generated its own figures. Raw data, restricted terminology and historical checkpoints remain outside this repository.

The upstream confirmatory protocol and SAP candidates were unsigned in the verified MASTER01 assessment. Confirmatory ROR, bootstrap and QBA analyses remain outside this descriptive scope.

For the separate Python integration pathway, see [Synthetic analysis](synthetic.md).
