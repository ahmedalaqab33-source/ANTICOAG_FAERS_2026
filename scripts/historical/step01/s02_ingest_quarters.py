"""s02 - Ingest DEMO / DRUG / INDI / REAC from the canonical FDA quarterly archives into a
partitioned Parquet store (all reports, all reactions; no renal or drug filtering).
THER / OUTC / RPSR / STAT are profiled (header + line count) but not stored.

Source zips are opened read-only; members are streamed to a transient staging file, parsed with
DuckDB (all VARCHAR, '$' delimited, no quoting), written to Parquet, and the staging file deleted.
Resumable: a quarter is skipped when its profile JSON already exists.

Usage: python s02_ingest_quarters.py [--quarters 2004Q1,2004Q2] [--force]
"""
import os, re, sys, json, zipfile, shutil, time, argparse
import duckdb
from common import load_cfg, ws, quarters, RunLog, assert_not_source

cfg = load_cfg()
ap = argparse.ArgumentParser(); ap.add_argument("--quarters"); ap.add_argument("--force", action="store_true")
args = ap.parse_args()
L = RunLog("s02_ingest_quarters")
canon = json.load(open(ws("01_SOURCE_INVENTORY", "canonical_archives.json"), encoding="utf-8"))
PQ = cfg["parquet_store"]; STG = cfg["staging_dir"]; PROF = ws("06_DATA_ENGINEERING", "quarter_profiles")
for d in (PQ, STG, PROF):
    assert_not_source(d, cfg); os.makedirs(d, exist_ok=True)
qs = args.quarters.split(",") if args.quarters else quarters(cfg["study_period"]["first"], cfg["study_period"]["last"])

con = duckdb.connect()
con.execute(f"SET memory_limit='{cfg['duckdb_memory_limit']}'; SET threads={cfg['duckdb_threads']}; SET preserve_insertion_order=true")
con.execute(f"SET temp_directory='{STG}/duckdb_tmp'")

# Harmonised output columns per table: target -> list of acceptable source names (first present wins)
MAP = {
    "DEMO": {"rid": ["primaryid", "isr"], "caseid": ["caseid", "case"], "caseversion": ["caseversion"],
             "foll_seq": ["foll_seq"], "i_f_cod": ["i_f_code", "i_f_cod"], "event_dt": ["event_dt"],
             "mfr_dt": ["mfr_dt"], "init_fda_dt": ["init_fda_dt"], "fda_dt": ["fda_dt"], "rept_cod": ["rept_cod"],
             "mfr_num": ["mfr_num"], "mfr_sndr": ["mfr_sndr"], "age": ["age"], "age_cod": ["age_cod"],
             "sex": ["sex", "gndr_cod"], "occp_cod": ["occp_cod"], "reporter_country": ["reporter_country"],
             "occr_country": ["occr_country"], "rept_dt": ["rept_dt"]},
    "DRUG": {"rid": ["primaryid", "isr"], "caseid": ["caseid"], "drug_seq": ["drug_seq"], "role_cod": ["role_cod"],
             "drugname": ["drugname"], "prod_ai": ["prod_ai"], "val_vbm": ["val_vbm"], "route": ["route"],
             "nda_num": ["nda_num"], "dose_vbm": ["dose_vbm"]},
    "INDI": {"rid": ["primaryid", "isr"], "caseid": ["caseid"], "indi_drug_seq": ["indi_drug_seq", "drug_seq"],
             "indi_pt": ["indi_pt"]},
    "REAC": {"rid": ["primaryid", "isr"], "caseid": ["caseid"], "pt": ["pt"], "drug_rec_act": ["drug_rec_act"]},
}
STORE = ("DEMO", "DRUG", "INDI", "REAC")


def header_cols(path):
    with open(path, "rb") as f:
        h = f.readline()
    h = h.decode("utf-8", errors="replace").replace("﻿", "").replace("ï»¿", "").rstrip("\r\n")
    cols = [c.strip().lower() for c in h.split("$")]
    while cols and cols[-1] == "":
        cols.pop()
    return cols


def count_lines(path):
    n, last = 0, b""
    with open(path, "rb") as f:
        while True:
            b = f.read(1 << 24)
            if not b:
                break
            n += b.count(b"\n"); last = b[-1:]
    return n + (1 if last not in (b"\n", b"") else 0)


for q in qs:
    prof_path = os.path.join(PROF, f"{q}.json")
    if os.path.exists(prof_path) and not args.force:
        L.log(f"{q} skip (profile exists)"); continue
    t0 = time.time()
    c = canon[q]; system = "AERS" if q < "2012Q4" else "FAERS"
    prof = {"quarter": q, "system": system, "archive": c["path"], "archive_sha256": c["sha256"],
            "archive_size": c["size"], "crc_test": c["crc_test"], "tables": {}, "deleted": {}}
    z = zipfile.ZipFile(c["path"])
    qstg = os.path.join(STG, q); os.makedirs(qstg, exist_ok=True)
    for tab, meta in sorted(c["tables_detail"].items()):
        dst = os.path.join(qstg, f"{tab}.txt")
        with z.open(meta["member"]) as src:  # CRC verified on full read
            data = src.read()
        try:
            text = data.decode("utf-8"); enc = "utf-8"
        except UnicodeDecodeError:
            text = data.decode("latin-1"); enc = "latin-1 (transcoded to utf-8 in staging)"
        del data
        with open(dst, "w", encoding="utf-8", newline="") as out:
            out.write(text)
        del text
        cols = header_cols(dst); nlines = count_lines(dst)
        tp = {"member": meta["member"], "uncompressed_bytes": meta["usize"], "compressed_bytes": meta["csize"],
              "columns": cols, "n_columns": len(cols), "physical_lines": nlines, "data_lines_expected": nlines - 1,
              "source_encoding": enc}
        if tab in STORE:
            # Each physical line is read as ONE string (no sniffing, no quoting) and split on '$' in SQL.
            # This is deterministic and tolerates the trailing '$' present in legacy AERS rows.
            dsp = dst.replace("\\", "/")
            k = len(cols)
            con.execute(f"""CREATE OR REPLACE TEMP TABLE raw AS SELECT string_split(rtrim(line, chr(13)), '$') AS f
                 FROM read_csv('{dsp}', delim='{chr(1)}', header=false, skip=1, columns={{'line':'VARCHAR'}},
                 quote='', escape='', auto_detect=false, encoding='utf-8', max_line_size=10000000,
                 parallel=false, ignore_errors=false)""")
            proj = ", ".join(f"f[{i + 1}] AS \"{cname}\"" for i, cname in enumerate(cols))
            con.execute(f"CREATE OR REPLACE TEMP TABLE t AS SELECT {proj}, len(f) AS _nf, "
                        f"array_to_string(f[{k + 1}:], '') AS _x1 FROM raw")
            con.execute("DROP TABLE raw")
            nrow = con.execute("SELECT count(*) FROM t").fetchone()[0]
            nextra = con.execute("SELECT count(*) FROM t WHERE coalesce(trim(_x1),'')<>''").fetchone()[0]
            nshort = con.execute(f"SELECT count(*) FROM t WHERE _nf < {k}").fetchone()[0]
            tp["rows_with_fewer_fields_than_header"] = nshort
            sel = []
            missing = []
            for tgt, srcs in MAP[tab].items():
                s = next((x for x in srcs if x in cols), None)
                if s is None:
                    sel.append(f"NULL::VARCHAR AS {tgt}"); missing.append(tgt)
                else:
                    sel.append(f"nullif(trim(\"{s}\"),'') AS {tgt}")
            outdir = os.path.join(PQ, tab.lower(), f"quarter={q}"); os.makedirs(outdir, exist_ok=True)
            outp = os.path.join(outdir, "part0.parquet").replace("\\", "/")
            con.execute(f"COPY (SELECT '{q}' AS quarter, '{system}' AS src_system, {', '.join(sel)} FROM t) "
                        f"TO '{outp}' (FORMAT parquet, COMPRESSION zstd)")
            nnull = con.execute(f"SELECT count(*) FROM read_parquet('{outp}') WHERE rid IS NULL").fetchone()[0]
            nonnum = con.execute(f"SELECT count(*) FROM read_parquet('{outp}') WHERE rid IS NOT NULL AND NOT regexp_full_match(rid,'[0-9]+')").fetchone()[0]
            tp.update({"parsed_rows": nrow, "rows_with_extra_fields": nextra, "line_minus_parsed": (nlines - 1) - nrow,
                       "harmonised_fields_absent": missing, "null_report_id": nnull, "non_numeric_report_id": nonnum,
                       "parquet": outp, "parquet_bytes": os.path.getsize(outp)})
            con.execute("DROP TABLE t")
        prof["tables"][tab] = tp
        os.remove(dst)
    # FDA deleted-case lists (FAERS 2019Q1+)
    for m in c.get("deleted_members", []):
        with z.open(m) as f:
            ids = [ln.strip() for ln in f.read().decode("latin-1").splitlines()]
        ids = [i for i in ids if re.fullmatch(r"\d+", i)]
        prof["deleted"][m] = len(ids)
        dd = os.path.join(PQ, "deleted_cases"); os.makedirs(dd, exist_ok=True)
        with open(os.path.join(dd, f"{q}__{os.path.basename(m)}.csv"), "w", encoding="utf-8") as f:
            f.write("caseid\n" + "\n".join(ids) + ("\n" if ids else ""))
    shutil.rmtree(qstg, ignore_errors=True)
    prof["runtime_s"] = round(time.time() - t0, 1)
    with open(prof_path, "w", encoding="utf-8") as f:
        json.dump(prof, f, indent=1)
    t = prof["tables"]
    L.log(f"{q} {system} DEMO={t.get('DEMO',{}).get('parsed_rows')} DRUG={t['DRUG']['parsed_rows']} "
          f"INDI={t['INDI']['parsed_rows']} REAC={t['REAC']['parsed_rows']} "
          f"gaps(DEMO/DRUG/INDI/REAC)={[t[k].get('line_minus_parsed') for k in STORE if k in t]} {prof['runtime_s']}s")
L.close()
