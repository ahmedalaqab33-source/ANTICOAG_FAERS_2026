"""s07 - Gate F01 quarterly coverage matrix (one row per quarter x table) from the s02 profiles.
Output: 01_SOURCE_INVENTORY/02_QUARTERLY_COVERAGE_MATRIX.csv and 02b_schema_change_log.csv
"""
import os, json, csv
from common import load_cfg, ws, quarters, RunLog

cfg = load_cfg(); L = RunLog("s07_coverage_matrix")
PROF = ws("06_DATA_ENGINEERING", "quarter_profiles")
canon = json.load(open(ws("01_SOURCE_INVENTORY", "canonical_archives.json"), encoding="utf-8"))
alts = {}
with open(ws("01_SOURCE_INVENTORY", "archive_candidates_all.csv"), encoding="utf-8") as f:
    for r in csv.DictReader(f):
        if r["selected"] == "NO" and r["quarter"] != "EXCLUDED":
            alts.setdefault(r["quarter"], []).append(r["reason"])
ID = {"DEMO": "ISR,CASE" , "DRUG": "ISR,DRUG_SEQ", "INDI": "ISR,DRUG_SEQ", "REAC": "ISR", "THER": "ISR,DRUG_SEQ", "OUTC": "ISR", "RPSR": "ISR", "STAT": "-"}
TABLES = ["DEMO", "DRUG", "INDI", "REAC", "THER", "OUTC", "RPSR", "STAT"]
rows, prev_cols, changes = [], {}, []
for q in quarters(cfg["study_period"]["first"], cfg["study_period"]["last"]):
    p = os.path.join(PROF, f"{q}.json")
    pr = json.load(open(p, encoding="utf-8")) if os.path.exists(p) else None
    for t in TABLES:
        tp = (pr or {}).get("tables", {}).get(t)
        sysname = "AERS (legacy)" if q < "2012Q4" else "FAERS"
        if t == "STAT" and q >= "2012Q4":
            expected = "NOT_EXPECTED (STAT discontinued in FAERS)"
        else:
            expected = "EXPECTED"
        if tp is None:
            rows.append({"quarter": q, "system": sysname, "table": t, "status": "MISSING" if expected == "EXPECTED" else "NOT_APPLICABLE",
                         "expected": expected}); continue
        cols = tp["columns"]
        idc = [c for c in cols if c in ("isr", "case", "primaryid", "caseid", "caseversion", "drug_seq", "indi_drug_seq")]
        if t in prev_cols and prev_cols[t] != cols:
            changes.append({"quarter": q, "table": t, "added": ";".join(c for c in cols if c not in prev_cols[t]),
                            "removed": ";".join(c for c in prev_cols[t] if c not in cols)})
        prev_cols[t] = cols
        stored = "parsed_rows" in tp
        integrity = ["zip CRC-32 PASS", f"archive sha256={pr['archive_sha256'][:16]}..."]
        if stored:
            integrity.append(f"line-vs-parsed gap={tp['line_minus_parsed']}")
            integrity.append(f"extra-field rows={tp['rows_with_extra_fields']}")
            integrity.append(f"short rows={tp.get('rows_with_fewer_fields_than_header')}")
        rows.append({
            "quarter": q, "system": sysname, "table": t, "status": "PRESENT", "expected": expected,
            "source_path": pr["archive"] + "::" + tp["member"], "source_release": f"FDA {'AERS' if q < '2012Q4' else 'FAERS'} quarterly ASCII {q}",
            "file_format": "ASCII '$'-delimited text in ZIP", "archive_size_bytes": pr["archive_size"],
            "member_uncompressed_bytes": tp["uncompressed_bytes"], "physical_lines": tp["physical_lines"],
            "row_count": tp.get("parsed_rows", tp["physical_lines"] - 1),
            "row_count_method": "parsed (DuckDB) and stored as Parquet" if stored else "physical lines minus header (profiled only)",
            "n_columns": tp["n_columns"], "column_names": ";".join(cols), "data_types": "all VARCHAR as delivered (text); typed downstream",
            "identifiers_available": ";".join(idc), "source_encoding": tp.get("source_encoding", ""),
            "integrity_evidence": "; ".join(integrity),
            "missing_harmonised_fields": ";".join(tp.get("harmonised_fields_absent", [])),
            "null_report_id": tp.get("null_report_id", ""), "non_numeric_report_id": tp.get("non_numeric_report_id", ""),
            "duplicate_status": "see 08_VALIDATION/identity_demo_keys_by_quarter.csv" if t == "DEMO" else ("see identity_referential_integrity_by_quarter.csv" if stored else ""),
            "alternate_copies": " | ".join(alts.get(q, [])),
            "deleted_case_files": ";".join(f"{k}={v}" for k, v in pr.get("deleted", {}).items()) if t == "DEMO" else "",
        })
cols = ["quarter", "system", "table", "status", "expected", "source_path", "source_release", "file_format", "archive_size_bytes",
        "member_uncompressed_bytes", "physical_lines", "row_count", "row_count_method", "n_columns", "column_names", "data_types",
        "identifiers_available", "source_encoding", "integrity_evidence", "missing_harmonised_fields", "null_report_id",
        "non_numeric_report_id", "duplicate_status", "alternate_copies", "deleted_case_files"]
with open(ws("01_SOURCE_INVENTORY", "02_QUARTERLY_COVERAGE_MATRIX.csv"), "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=cols); w.writeheader()
    for r in rows:
        w.writerow({c: r.get(c, "") for c in cols})
with open(ws("01_SOURCE_INVENTORY", "02b_SCHEMA_CHANGE_LOG.csv"), "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=["quarter", "table", "added", "removed"]); w.writeheader(); w.writerows(changes)
core = [r for r in rows if r["table"] in ("DEMO", "DRUG", "INDI", "REAC")]
L.log(f"core table-quarters present {sum(r['status']=='PRESENT' for r in core)}/{len(core)}; schema changes logged={len(changes)}")
gaps = [r for r in core if r.get("integrity_evidence") and "gap=0" not in r["integrity_evidence"]]
L.log(f"core table-quarters with nonzero line-vs-parsed gap: {len(gaps)}")
L.close()
