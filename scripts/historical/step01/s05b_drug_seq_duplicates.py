"""s05b - Characterise non-unique (quarter, rid, drug_seq) keys in DRUG: do duplicated keys ever carry
different drug names or roles (which would make INDI->DRUG linkage ambiguous)?
Output: 08_VALIDATION/identity_drug_seq_duplicate_characterisation.csv
"""
import os, csv, duckdb
from common import load_cfg, ws, RunLog
cfg = load_cfg(); L = RunLog("s05b_drug_seq_duplicates")
con = duckdb.connect(); con.execute(f"SET memory_limit='{cfg['duckdb_memory_limit']}'")
con.execute(f"CREATE VIEW drug AS SELECT * FROM read_parquet('{cfg['parquet_store']}/drug/*/*.parquet', hive_partitioning=true)")
cur = con.execute("""WITH d AS (SELECT quarter, rid, drug_seq, count(*) n,
        count(DISTINCT upper(trim(coalesce(drugname,'')))) nnames, count(DISTINCT coalesce(role_cod,'')) nroles,
        count(DISTINCT coalesce(drugname,'')||'|'||coalesce(role_cod,'')||'|'||coalesce(prod_ai,'')||'|'||coalesce(route,'')||'|'||coalesce(dose_vbm,'')||'|'||coalesce(val_vbm,'')||'|'||coalesce(nda_num,'')) nfull
      FROM drug GROUP BY ALL HAVING count(*) > 1)
   SELECT quarter, count(*) duplicated_keys, sum(n) rows_in_duplicated_keys,
          sum((nnames>1)::INT) keys_with_different_drugnames, sum((nroles>1)::INT) keys_with_different_roles,
          sum((nfull=1)::INT) keys_fully_identical_on_selected_fields
   FROM d GROUP BY 1 ORDER BY 1""")
cols = [x[0] for x in cur.description]; rows = cur.fetchall()
with open(ws("08_VALIDATION", "identity_drug_seq_duplicate_characterisation.csv"), "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f); w.writerow(cols); w.writerows(rows)
L.log(f"quarters with duplicated keys: {len(rows)}; keys={sum(r[1] for r in rows)}; with different names={sum(r[3] for r in rows)}; different roles={sum(r[4] for r in rows)}")
L.close()
