"""s01 - Read-only discovery of FAERS/AERS resources and canonical quarterly archive selection.

Outputs:
  01_SOURCE_INVENTORY/01_SOURCE_DATA_INVENTORY.csv        (all relevant resources found)
  01_SOURCE_INVENTORY/canonical_archives.json             (one archive per quarter, used by s02)
  01_SOURCE_INVENTORY/archive_candidates_all.csv          (every candidate zip per quarter + selection reason)
No source file is modified; zips are opened read-only and CRC-tested.
"""
import os, re, csv, json, zipfile
from common import load_cfg, ws, quarters, sha256, RunLog

cfg = load_cfg()
L = RunLog("s01_source_inventory")
RAW = cfg["source_roots_readonly"]["faers_raw_root"]
SKIP_DIR = re.compile(r"^(\.tmp|Rtmp|\.opera|PhotoCache|msohtml|Diagnostics|ListSync|node_modules|\.git|\.Rproj\.user|_temp_R)", re.I)
ZIP_RX = re.compile(r"^(?:f?aers)_ascii_(\d{4})q([1-4])\.(?:zip|zip\.zip)$", re.I)

# --- 1. Candidate quarterly archives under the raw root --------------------------------------
cands = []
for root, dirs, files in os.walk(RAW):
    for fn in files:
        m = ZIP_RX.match(fn)
        full = os.path.join(root, fn)
        if m:
            cands.append({"quarter": f"{m.group(1)}Q{m.group(2)}", "path": full.replace("\\", "/"),
                          "size": os.path.getsize(full), "name": fn})
        elif re.search(r"ascii_\d{4}q\d", fn, re.I):
            # excluded look-alikes (quarantined, partial downloads)
            cands.append({"quarter": "EXCLUDED", "path": full.replace("\\", "/"), "size": os.path.getsize(full), "name": fn})
L.log(f"candidate archive files: {len(cands)}")

def zip_profile(path):
    z = zipfile.ZipFile(path)
    infos = [i for i in z.infolist() if not i.is_dir()]
    tables = {}
    for i in infos:
        b = os.path.basename(i.filename)
        m = re.match(r"^(DEMO|DRUG|INDI|REAC|OUTC|RPSR|THER|STAT)(\d\d)Q(\d)(?:_new)?\.TXT$", b, re.I)  # 2018Q1 ships DEMO18Q1_new.txt
        if m:
            tables[m.group(1).upper()] = {"member": i.filename, "usize": i.file_size, "csize": i.compress_size,
                                          "yy": m.group(2), "q": m.group(3)}
    deleted = [i.filename for i in infos if re.search(r"delete", i.filename, re.I) and i.filename.lower().endswith(".txt")]
    return z, tables, deleted

rows_all, canon = [], {}
byq = {}
for c in cands:
    byq.setdefault(c["quarter"], []).append(c)
for q in sorted(byq):
    group = byq[q]
    for c in group:
        c["sha256"] = sha256(c["path"])
        if q == "EXCLUDED":
            c["selected"] = "NO"; c["reason"] = "name/extension marks quarantine or partial download"
            continue
        try:
            z, tables, deleted = zip_profile(c["path"])
            bad = z.testzip()
            c["crc_test"] = "PASS" if bad is None else f"FAIL:{bad}"
            c["tables"] = ";".join(sorted(tables)); c["deleted_members"] = ";".join(deleted)
            # internal year/quarter must match file name
            yq = {f"20{v['yy']}Q{v['q']}" for v in tables.values()}
            c["internal_quarter_match"] = "YES" if yq == {q} else f"NO:{sorted(yq)}"
            c["_tables"] = tables; c["_deleted"] = deleted
        except Exception as e:
            c["crc_test"] = f"ERROR:{e}"; c["internal_quarter_match"] = "UNKNOWN"
    ok = [c for c in group if q != "EXCLUDED" and c.get("crc_test") == "PASS" and c.get("internal_quarter_match") == "YES"]
    # Preference: the copy inside <year>/fda_ascii/ or faers_pkg or archives; then shortest path
    ok.sort(key=lambda c: (0 if "/fda_ascii/" in c["path"] else 1, len(c["path"])))
    for i, c in enumerate(ok):
        c["selected"] = "YES" if i == 0 else "NO"
        c["reason"] = "canonical (CRC PASS, internal quarter matches)" if i == 0 else (
            "duplicate copy; identical SHA256 to canonical" if c["sha256"] == ok[0]["sha256"] else "alternate copy; different SHA256")
    for c in group:
        c.setdefault("selected", "NO"); c.setdefault("reason", "failed CRC or quarter check")
    if ok:
        canon[q] = {k: v for k, v in ok[0].items() if not k.startswith("_")}
        canon[q]["tables_detail"] = ok[0]["_tables"]; canon[q]["deleted_members"] = ok[0]["_deleted"]

with open(ws("01_SOURCE_INVENTORY", "archive_candidates_all.csv"), "w", newline="", encoding="utf-8") as f:
    cols = ["quarter", "name", "path", "size", "sha256", "crc_test", "internal_quarter_match", "tables", "deleted_members", "selected", "reason"]
    w = csv.DictWriter(f, fieldnames=cols, extrasaction="ignore"); w.writeheader()
    for c in sorted(cands, key=lambda c: (c["quarter"], c["path"])):
        w.writerow(c)
with open(ws("01_SOURCE_INVENTORY", "canonical_archives.json"), "w", encoding="utf-8") as f:
    json.dump(canon, f, indent=1)
study = quarters(cfg["study_period"]["first"], cfg["study_period"]["last"])
missing = [q for q in study if q not in canon]
L.log(f"canonical quarters in study period: {sum(q in canon for q in study)}/{len(study)}; missing={missing}")

# --- 2. Broad resource inventory across authorised search roots -------------------------------
PAT = [
    ("FAERS_QUARTERLY_ARCHIVE", re.compile(r"ascii_\d{4}q\d", re.I)),
    ("FAERS_EXTRACTED_TABLE", re.compile(r"^(demo|drug|indi|reac|ther|outc|rpsr|stat)\d\dq\d(_new)?\.txt$", re.I)),
    ("FAERS_DELETED_CASES", re.compile(r"delete.*\.txt$", re.I)),
    ("PARQUET", re.compile(r"\.parquet$", re.I)),
    ("DUCKDB", re.compile(r"\.(duckdb|ddb)$", re.I)),
    ("MEDDRA_ASCII", re.compile(r"^(pt|llt|hlt|hlgt|soc|mdhier|smq_list|smq_content|hlt_pt|hlgt_hlt|soc_hlgt|meddra_release|meddra_history_english|intl_ord)\.asc$", re.I)),
    ("RXNORM", re.compile(r"rxnorm|rxn(conso|rel|sat)\.rrf|rxcui", re.I)),
    ("RENAL_FROZEN_OR_DERIVED_TABLE", re.compile(r"^(demo|drug|reac|indi)_.*\.(rds|parquet|csv)$", re.I)),
    ("MANIFEST_OR_QC", re.compile(r"(manifest|sha256|checksum|_qc_|qc_report|freeze_marker|dedup_rule)", re.I)),
    ("DRUG_IDENTITY_RESOURCE", re.compile(r"(ingredient_mapping|name_mapping|drug_vocabulary|manual_overrides|identity)", re.I)),
    ("FDA_DOCUMENTATION", re.compile(r"^(asc_nts?|readme|faqs?)(\.|-)", re.I)),
]
inv = []
for root0 in cfg["source_roots_readonly"]["search_roots"]:
    for root, dirs, files in os.walk(root0):
        dirs[:] = [d for d in dirs if not SKIP_DIR.match(d)]
        for fn in files:
            for cat, rx in PAT:
                if rx.search(fn):
                    full = os.path.join(root, fn)
                    try:
                        st = os.stat(full)
                    except OSError:
                        continue
                    inv.append({"category": cat, "path": full.replace("\\", "/"), "file_name": fn,
                                "extension": os.path.splitext(fn)[1].lower(), "size_bytes": st.st_size,
                                "modified": __import__("datetime").datetime.fromtimestamp(st.st_mtime).isoformat(timespec="seconds"),
                                "root": root0})
                    break
L.log(f"resource inventory rows: {len(inv)}")
selected_paths = {c["path"]: c for c in cands}
with open(ws("01_SOURCE_INVENTORY", "01_SOURCE_DATA_INVENTORY.csv"), "w", newline="", encoding="utf-8") as f:
    cols = ["category", "path", "file_name", "extension", "size_bytes", "modified", "root", "faers_quarter",
            "canonical_for_study", "sha256", "zip_crc_test", "notes"]
    w = csv.DictWriter(f, fieldnames=cols); w.writeheader()
    for r in sorted(inv, key=lambda r: (r["category"], r["path"])):
        c = selected_paths.get(r["path"])
        r["faers_quarter"] = c["quarter"] if c else ""
        r["canonical_for_study"] = (c.get("selected", "") if c else "")
        r["sha256"] = c.get("sha256", "") if c else ""
        r["zip_crc_test"] = c.get("crc_test", "") if c else ""
        notes = []
        if r["category"] == "RENAL_FROZEN_OR_DERIVED_TABLE":
            notes.append("RENAL-FAERS derived R object; read-only; not reused as analytic source in STEP 01 (no INDI table frozen)")
        if r["category"] == "MEDDRA_ASCII":
            notes.append("licensed MedDRA distribution; used locally only; never packaged")
        r["notes"] = "; ".join(notes)
        w.writerow(r)
L.close()
