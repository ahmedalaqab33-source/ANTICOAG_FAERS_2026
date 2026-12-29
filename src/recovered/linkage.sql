CREATE OR REPLACE TABLE ac_sel AS SELECT r.*, s.caseid, s.fda_date, s.reporter_country,
        CAST(substr(r.quarter,1,4) AS INTEGER) AS fda_year
   FROM ac_rows r JOIN sel s ON s.quarter=r.quarter AND s.rid=r.rid
   WHERE NOT r.ambiguous AND r.agent IS NOT NULL;
CREATE OR REPLACE TABLE ra AS SELECT quarter, rid, caseid, agent, fda_year, src_system,
      CASE WHEN bool_or(role_cod='PS') THEN 'PS' WHEN bool_or(role_cod='SS') THEN 'SS' WHEN bool_or(role_cod='I') THEN 'I'
           WHEN bool_or(role_cod='C') THEN 'C' ELSE 'UNK' END AS best_role,
      bool_and(tier='A') AS exact_only, list(DISTINCT drug_seq) AS seqs
   FROM ac_sel GROUP BY ALL;
CREATE OR REPLACE TABLE ra_ind AS
   WITH rep_has AS (SELECT DISTINCT quarter, rid FROM ind_link),
        lk AS (SELECT a.quarter, a.rid, a.agent, list(DISTINCT g.indication_group) FILTER (WHERE g.indication_group IS NOT NULL) grps,
                      count(g.indi_pt) n_ind_rows
               FROM (SELECT quarter, rid, agent, unnest(seqs) AS drug_seq FROM ra) a
               LEFT JOIN ind_link_g g ON g.quarter=a.quarter AND g.rid=a.rid AND g.drug_seq=a.drug_seq GROUP BY ALL),
        repg AS (SELECT quarter, rid, list(DISTINCT indication_group) rep_grps FROM ind_link_g GROUP BY ALL)
   SELECT ra.*, lk.grps, lk.n_ind_rows, (h.rid IS NOT NULL) AS report_has_any_indi, repg.rep_grps
   FROM ra JOIN lk USING (quarter, rid, agent)
   LEFT JOIN rep_has h USING (quarter, rid) LEFT JOIN repg USING (quarter, rid);
CREATE OR REPLACE TABLE ra_status AS SELECT *,
     list_filter(coalesce(grps, []), lambda x: x NOT IN ('I0','I5','I8')) AS informative,
     CASE WHEN n_ind_rows > 0 THEN 'LINKED' WHEN report_has_any_indi THEN 'UNLINKED_REPORT_HAS_OTHER_INDI' ELSE 'NO_INDI_IN_REPORT' END AS link_status
   FROM ra_ind;
CREATE OR REPLACE TABLE ra_final AS SELECT *,
     CASE WHEN link_status<>'LINKED' THEN 'MISSING_UNLINKED'
          WHEN len(informative)=0 THEN 'LINKED_NONINFORMATIVE_ONLY'
          WHEN len(list_distinct(list_transform(informative, lambda x: CASE WHEN x LIKE 'I1%' OR x LIKE 'I6%' THEN 'A' WHEN x LIKE 'I2%' THEN 'B' WHEN x LIKE 'I3%' THEN 'C' WHEN x LIKE 'I4%' THEN 'D' ELSE 'OTHER' END)))>1 THEN 'LINKED_MULTIPLE_INDICATION_DOMAINS'
          ELSE 'LINKED_SINGLE_INFORMATIVE_DOMAIN' END AS indication_status FROM ra_status;
