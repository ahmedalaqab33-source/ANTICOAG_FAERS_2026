CREATE VIEW outcomes AS SELECT *,
CASE
                WHEN indication_status IN (
                    'MISSING_UNLINKED',
                    'LINKED_NONINFORMATIVE_ONLY'
                )
                THEN 1 ELSE 0
            END AS broad_c4,

            CASE
                WHEN link_status IN (
                    'NO_INDI_IN_REPORT',
                    'UNLINKED_REPORT_HAS_OTHER_INDI'
                )
                THEN 1 ELSE 0
            END AS strict_c4
FROM ra_final;
