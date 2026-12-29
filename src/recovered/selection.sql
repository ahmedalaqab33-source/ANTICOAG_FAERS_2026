CREATE OR REPLACE TABLE demo_k AS SELECT quarter, src_system, rid, caseid, caseversion, fda_dt, init_fda_dt,
       i_f_cod, event_dt, sex, age, age_cod, reporter_country, occr_country, foll_seq,
       try_cast(caseversion AS INTEGER) AS cv, try_strptime(fda_dt, '%Y%m%d') AS fda_date
     FROM demo;
CREATE OR REPLACE TABLE selected AS SELECT quarter, src_system, rid, caseid, cv AS caseversion_num, fda_dt, fda_date, event_dt,
        sex, age, age_cod, reporter_country, i_f_cod
     FROM (SELECT *, row_number() OVER (PARTITION BY caseid ORDER BY (src_system='FAERS') DESC, cv DESC NULLS LAST,
                  fda_date DESC NULLS LAST, quarter DESC, try_cast(rid AS BIGINT) DESC) rn
           FROM demo_k WHERE caseid IS NOT NULL) WHERE rn=1;
ALTER TABLE selected ADD COLUMN fda_deleted BOOLEAN;
UPDATE selected SET fda_deleted = caseid IN (SELECT caseid FROM deleted);
