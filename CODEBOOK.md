# Aggregate codebook

| Field | Meaning |
| --- | --- |
| agent | Standardized oral anticoagulant name |
| total_PS_units | Primary-suspect report–agent units |
| missing_C4 | Units meeting the historical effective-missingness rule |
| non_C4 | Complement of C4 among PS units |
| missing_C4_percent | 100 × missing_C4 / total_PS_units |
| fda_year | Archive-quarter year in the historical annual output |
| n_any_role | Report–agent units across all recognized roles |
| n_ps | Primary-suspect units |
| n_suspect | Primary and secondary suspect units |
| n_units | Denominator within a period stratum |
| h_effectively_missing_C4 | C4 units within a period stratum |
| small_denominator | Historical small-denominator flag |

Other columns in the preserved source tables are historical subgroup counts, proportions or plotting metadata. They should not be interpreted as independent clinical diagnoses.

