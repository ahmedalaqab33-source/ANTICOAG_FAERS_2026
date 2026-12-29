"""Synthetic demonstration. Never reads research data."""
import argparse
import csv
import tempfile
from pathlib import Path

import duckdb
from src.recovered import archive, harmonize, models
from src.recovered.integrity import sha256_file
from src.recovered.intervals import wilson
from src.recovered.sensitivity import common_periods

SQL = Path(__file__).parent / "src" / "recovered"


def fixture(path):
    with path.open("w", encoding="utf8", newline="") as stream:
        stream.write("RID$CASEID$CASEVERSION$AGENT\n")
        for i, agent in enumerate(models.AGENTS):
            for j in range(120):
                rid = 1000 + i * 120 + j
                stream.write("$".join([str(rid), str(rid), "2", agent]) + "\n")
        stream.write("11$1000$1$WARFARIN\n12$12$1$WARFARIN\n")


def ingest(path):
    if archive.header_cols(path) != "rid caseid caseversion agent".split():
        raise ValueError("Unexpected synthetic columns")
    with path.open(encoding="utf8") as stream:
        rows = list(csv.reader(stream, delimiter="$"))[1:]
    if not rows or any(len(r) != 4 for r in rows):
        raise ValueError("Malformed row")
    if len({r[0] for r in rows}) != len(rows):
        raise ValueError("Duplicate synthetic report header")
    return rows


def build(path):
    rows = ingest(path)
    db = duckdb.connect(":memory:", config={"threads": 1})
    db.execute("CREATE TABLE input(rid VARCHAR, caseid VARCHAR, caseversion VARCHAR, agent VARCHAR)")
    db.executemany("INSERT INTO input VALUES (?,?,?,?)", rows)
    db.execute("""
        CREATE VIEW demo AS SELECT '2018Q1' AS "quarter",
            'FAERS' src_system, rid, caseid, caseversion, '20180102' fda_dt,
            NULL init_fda_dt, NULL i_f_cod, NULL event_dt, 'F' sex,
            NULL age, NULL age_cod, 'US' reporter_country, NULL occr_country, NULL foll_seq FROM input;
        CREATE TABLE deleted AS SELECT '12' caseid;
    """)
    db.execute((SQL / "selection.sql").read_text())
    db.execute("""
        CREATE VIEW sel AS SELECT * FROM selected WHERE NOT fda_deleted;
        CREATE VIEW ac_rows AS
          SELECT d.quarter, d.rid, d.src_system, i.agent, 1 drug_seq,
                 'PS' role_cod, false ambiguous, 'A' tier FROM demo d JOIN input i USING(rid)
          UNION ALL SELECT '2018Q1','1000','FAERS','APIXABAN',2,'SS',false,'A'
          UNION ALL SELECT '2018Q1','1001','FAERS','WARFARIN',2,'C',false,'A';
        CREATE VIEW ind_link_g AS
          SELECT quarter, rid, CASE WHEN rid::INT % 10 = 1 THEN 9 ELSE 1 END drug_seq,
                 'synthetic' indi_pt,
                 CASE WHEN rid::INT % 10 IN (2,3) OR rid::INT % 120 < (rid::INT-1000)//120 * 5
                      THEN 'I0' ELSE 'I1' END indication_group
          FROM demo WHERE rid::INT % 10 <> 0;
        CREATE VIEW ind_link AS SELECT * FROM ind_link_g;
    """)
    for name in ("linkage", "outcomes"):
        db.execute((SQL / (name + ".sql")).read_text())
    return db


def run(out):
    out.mkdir(parents=True, exist_ok=False)
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "fixture.txt"
        fixture(path)
        with build(path) as db:
            frame = db.sql("SELECT o.*, s.reporter_country, s.sex FROM outcomes o JOIN sel s USING (quarter,rid) WHERE best_role='PS' ORDER BY rid,agent").df()
    frame["archive_period"] = frame.fda_year.map(harmonize.period)
    frame["sex_group"] = frame.sex.map(harmonize.normalize_sex)
    frame["reporter_region"] = frame.reporter_country.map(harmonize.normalize_country)
    if common_periods(frame, "broad_c4") != ["2017_2020"]:
        raise RuntimeError("Synthetic support failed")
    for ledger in (models.QC, models.GATES, models.MODEL_ROWS, models.COEFFICIENTS,
                   models.MARGINALS, models.CONTRASTS):
        ledger.clear()
    model = models.fit_model(frame, "broad_c4", "SYNTHETIC")
    models.marginal_standardization(model, models.common_target(frame))
    if len(models.CONTRASTS) != 10 or len(models.MARGINALS) != 5:
        raise RuntimeError("Incomplete contrasts")
    with (out / "synthetic.csv").open("w", newline="", encoding="utf8") as stream:
        writer = csv.writer(stream)
        writer.writerow(["scope", "agent", "n", "broad", "strict", "lower", "upper", "adjusted"])
        bars = []
        for i, row in enumerate(models.MARGINALS):
            agent = row["agent"]
            group = frame.loc[frame.agent == agent]
            k, n = int(group.broad_c4.sum()), len(group)
            lo, hi = wilson(k, n)
            prob = row["adjusted_probability"]
            writer.writerow(["SYNTHETIC", agent, n, k, int(group.strict_c4.sum()),
                             f"{lo:.6f}", f"{hi:.6f}", f"{prob:.6f}"])
            y = 65 + 36 * i
            bars.append(f'<text x="16" y="{y+15}">{agent}</text>'
                        f'<rect x="160" y="{y}" width="{300*prob:.2f}" height="20" fill="#087e83"/>'
                        f'<text x="{170+300*prob:.2f}" y="{y+15}">{prob:.1%}</text>')
    svg = ('<svg xmlns="http://www.w3.org/2000/svg" width="540" height="260">'
           '<rect width="100%" height="100%" fill="white"/><g font-family="sans-serif" fill="#18334a">'
           '<text x="16" y="32" font-weight="bold">SYNTHETIC | Standardized broad outcome</text>'
           + "".join(bars) + "</g></svg>")
    (out / "synthetic.svg").write_bytes(svg.encode())
    hashes = "".join(f"{sha256_file(f)}  {f.name}\n" for f in sorted(out.iterdir()))
    (out / "SHA256SUMS").write_bytes(hashes.encode())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="A new directory")
    run(parser.parse_args().output)
