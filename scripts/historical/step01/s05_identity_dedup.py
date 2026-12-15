"""s05 - Report identity, version selection (deduplication) and referential-integrity audit
over ALL ingested FAERS/AERS reports 2004Q1-2025Q4 (no drug, renal or event filtering).

Analytical keys:
  report-version key  = (quarter, rid)           rid = ISR (AERS) or PRIMARYID (FAERS)
  case key            = caseid                   CASE (AERS) or CASEID (FAERS); cross-system identity tested here
  drug-row key        = (quarter, rid, drug_seq)
  indication link     = INDI(quarter, rid, indi_drug_seq) -> DRUG(quarter, rid, drug_seq)
Outputs: 08_VALIDATION/identity_*.csv, 06_DATA_ENGINEERING/derived/selected_report_versions.parquet
"""
import os, csv, glob
import duckdb
from common import load_cfg, ws, RunLog

cfg = load_cfg(); L = RunLog("s05_identity_dedup")
PQ = cfg["parquet_store"]; DER = ws("06_DATA_ENGINEERING", "derived"); os.makedirs(DER, exist_ok=True)
V = ws("08_VALIDATION")
con = duckdb.connect(os.path.join(DER, "anticoag_step01.duckdb"))
con.execute(f"SET memory_limit='{cfg['duckdb_memory_limit']}'; SET threads={cfg['duckdb_threads']}; SET preserve_insertion_order=false")
con.execute(f"SET temp_directory='{cfg['staging_dir']}/duckdb_tmp'")
for t in ("demo", "drug", "indi", "reac"):
    con.execute(f"CREATE OR REPLACE VIEW {t} AS SELECT * FROM read_parquet('{PQ}/{t}/*/*.parquet', hive_partitioning=true)")
dels = glob.glob(f"{PQ}/deleted_cases/*.csv")
con.execute("CREATE OR REPLACE TABLE deleted AS SELECT DISTINCT trim(caseid) AS caseid FROM read_csv(?, columns={'caseid':'VARCHAR'}, header=true)", [dels])
L.log(f"deleted-case files={len(dels)} distinct deleted caseids={con.execute('select count(*) from deleted').fetchone()[0]}")

def dump(sql, fn):
    cur = con.execute(sql); cols = [d[0] for d in cur.description]; data = cur.fetchall()
    with open(os.path.join(V, fn), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f); w.writerow(cols); w.writerows(data)
    L.log(f"wrote {fn} ({len(data)} rows)")
    return cols, data

# 1. Per-quarter key integrity -----------------------------------------------------------------
con.execute("""CREATE OR REPLACE TABLE demo_k AS SELECT quarter, src_system, rid, caseid, caseversion, fda_dt, init_fda_dt,
       i_f_cod, event_dt, sex, age, age_cod, reporter_country, occr_country, foll_seq,
       try_cast(caseversion AS INTEGER) AS cv, try_strptime(fda_dt, '%Y%m%d') AS fda_date
     FROM demo""")
dump("""SELECT quarter, any_value(src_system) src_system, count(*) demo_rows, count(DISTINCT rid) distinct_rid,
        count(*)-count(DISTINCT rid) duplicate_rid_rows, count(*) FILTER (WHERE rid IS NULL) null_rid,
        count(*) FILTER (WHERE caseid IS NULL) null_caseid, count(DISTINCT caseid) distinct_caseid,
        count(*) FILTER (WHERE src_system='FAERS' AND rid <> caseid || caseversion) primaryid_ne_caseid_caseversion,
        count(*) FILTER (WHERE fda_date IS NULL) unparseable_fda_dt
     FROM demo_k GROUP BY quarter ORDER BY quarter""", "identity_demo_keys_by_quarter.csv")

# 2. Same report-version id released in more than one quarter --------------------------------
dump("""SELECT src_system, n_quarters, count(*) n_rids FROM (SELECT src_system, rid, count(DISTINCT quarter) n_quarters
     FROM demo_k GROUP BY 1,2) GROUP BY 1,2 ORDER BY 1,2""", "identity_rid_repeated_across_quarters.csv")

# 3. ISR / PRIMARYID numeric collision across systems ------------------------------------------
dump("""SELECT count(*) AS n_ids_present_as_both_AERS_ISR_and_FAERS_PRIMARYID FROM
     (SELECT DISTINCT rid FROM demo_k WHERE src_system='AERS') a JOIN (SELECT DISTINCT rid FROM demo_k WHERE src_system='FAERS') f USING (rid)""",
     "identity_isr_primaryid_collision.csv")

# 4. Cross-system case identity: legacy CASE vs FAERS CASEID concordance -------------------------
con.execute("""CREATE OR REPLACE TABLE last_aers AS SELECT * FROM (SELECT *, row_number() OVER (PARTITION BY caseid ORDER BY fda_date DESC NULLS LAST, quarter DESC, try_cast(rid AS BIGINT) DESC) rn
     FROM demo_k WHERE src_system='AERS') WHERE rn=1""")
con.execute("""CREATE OR REPLACE TABLE first_faers AS SELECT * FROM (SELECT *, row_number() OVER (PARTITION BY caseid ORDER BY cv ASC NULLS LAST, quarter ASC) rn
     FROM demo_k WHERE src_system='FAERS') WHERE rn=1""")
dump("""SELECT count(*) n_shared_caseids,
        avg(CASE WHEN a.sex IS NOT NULL AND f.sex IS NOT NULL THEN (a.sex=f.sex)::INT END) sex_concordance,
        avg(CASE WHEN a.event_dt IS NOT NULL AND f.event_dt IS NOT NULL THEN (a.event_dt=f.event_dt)::INT END) event_dt_concordance,
        avg(CASE WHEN a.age IS NOT NULL AND f.age IS NOT NULL THEN (try_cast(a.age AS DOUBLE)=try_cast(f.age AS DOUBLE))::INT END) age_concordance,
        (SELECT count(*) FROM last_aers) n_aers_cases, (SELECT count(*) FROM first_faers) n_faers_cases
     FROM last_aers a JOIN first_faers f USING (caseid)""", "identity_cross_system_case_concordance.csv")

# 5. Version selection (proposed primary deduplication rule) -----------------------------------
#    One version per caseid: FAERS before AERS; highest CASEVERSION; latest FDA_DT; latest quarter; highest rid.
con.execute("""CREATE OR REPLACE TABLE selected AS SELECT quarter, src_system, rid, caseid, cv AS caseversion_num, fda_dt, fda_date, event_dt,
        sex, age, age_cod, reporter_country, i_f_cod
     FROM (SELECT *, row_number() OVER (PARTITION BY caseid ORDER BY (src_system='FAERS') DESC, cv DESC NULLS LAST,
                  fda_date DESC NULLS LAST, quarter DESC, try_cast(rid AS BIGINT) DESC) rn
           FROM demo_k WHERE caseid IS NOT NULL) WHERE rn=1""")
con.execute("ALTER TABLE selected ADD COLUMN fda_deleted BOOLEAN")
con.execute("UPDATE selected SET fda_deleted = caseid IN (SELECT caseid FROM deleted)")
n = con.execute("SELECT count(*), count(*) FILTER (WHERE fda_deleted), count(*) FILTER (WHERE NOT fda_deleted) FROM selected").fetchone()
L.log(f"selected case versions={n[0]} fda_deleted={n[1]} retained={n[2]}")
con.execute(f"COPY (SELECT * FROM selected WHERE NOT fda_deleted) TO '{DER}/selected_report_versions.parquet' (FORMAT parquet, COMPRESSION zstd)")
dump("""SELECT substr(quarter,1,4) AS year_of_selected_version, src_system, count(*) n_selected, count(*) FILTER (WHERE fda_deleted) n_fda_deleted
     FROM selected GROUP BY 1,2 ORDER BY 1,2""", "identity_selected_versions_by_year.csv")
dump("""SELECT 'demo_rows' metric, count(*) AS n FROM demo_k UNION ALL
        SELECT 'distinct (quarter,rid)', count(*) FROM (SELECT DISTINCT quarter, rid FROM demo_k) UNION ALL
        SELECT 'distinct caseid', count(DISTINCT caseid) FROM demo_k UNION ALL
        SELECT 'selected versions (one per caseid)', count(*) FROM selected UNION ALL
        SELECT 'selected versions flagged FDA-deleted', count(*) FROM selected WHERE fda_deleted UNION ALL
        SELECT 'retained deduplicated reports', count(*) FROM selected WHERE NOT fda_deleted""", "identity_dedup_flow.csv")

# 6. Referential integrity per quarter (child tables vs DEMO of the same quarter) --------------
con.execute("CREATE OR REPLACE TABLE demo_qr AS SELECT DISTINCT quarter, rid FROM demo_k")
con.execute("CREATE OR REPLACE TABLE drug_k AS SELECT quarter, src_system, rid, drug_seq, role_cod FROM drug")
con.execute("CREATE OR REPLACE TABLE indi_k AS SELECT quarter, src_system, rid, indi_drug_seq, indi_pt FROM indi")
dump("""WITH d AS (SELECT quarter, count(*) n, count(*) FILTER (WHERE (quarter,rid) NOT IN (SELECT quarter, rid FROM demo_qr)) orphan,
                   count(*) - count(DISTINCT (rid, drug_seq)) dup_seq, count(*) FILTER (WHERE drug_seq IS NULL) null_seq
              FROM drug_k GROUP BY quarter),
          i AS (SELECT quarter, count(*) n, count(*) FILTER (WHERE (quarter,rid) NOT IN (SELECT quarter, rid FROM demo_qr)) orphan
              FROM indi_k GROUP BY quarter),
          r AS (SELECT quarter, count(*) n, count(*) FILTER (WHERE (quarter,rid) NOT IN (SELECT quarter, rid FROM demo_qr)) orphan
              FROM (SELECT quarter, rid FROM reac) GROUP BY quarter),
          il AS (SELECT i.quarter, count(*) n_indi, count(d.rid) linked, count(*) FILTER (WHERE d.rid IS NULL) unlinked
              FROM indi_k i LEFT JOIN (SELECT DISTINCT quarter, rid, drug_seq FROM drug_k) d
                ON i.quarter=d.quarter AND i.rid=d.rid AND i.indi_drug_seq=d.drug_seq GROUP BY i.quarter)
     SELECT d.quarter, d.n drug_rows, d.orphan drug_orphan_rows, d.dup_seq drug_duplicate_rid_seq, d.null_seq drug_null_seq,
            i.n indi_rows, i.orphan indi_orphan_rows, r.n reac_rows, r.orphan reac_orphan_rows,
            il.linked indi_rows_linked_to_drug_seq, il.unlinked indi_rows_unlinked_to_drug_seq,
            round(il.linked::DOUBLE / nullif(il.n_indi,0), 6) indi_drug_seq_link_rate
     FROM d LEFT JOIN i USING (quarter) LEFT JOIN r USING (quarter) LEFT JOIN il USING (quarter) ORDER BY d.quarter""",
     "identity_referential_integrity_by_quarter.csv")
L.close()
