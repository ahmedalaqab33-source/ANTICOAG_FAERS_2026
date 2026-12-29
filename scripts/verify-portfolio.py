"""Check the public evidence behind the README and render its chart on request."""
import ast
import csv
import hashlib
import re
import sys
from pathlib import Path
from xml.sax.saxutils import escape

ROOT = Path(__file__).resolve().parents[1]


def rows(path):
    with (ROOT / path).open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def check(condition, message):
    if not condition:
        raise ValueError(message)


def chart(data):
    parts = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 960 386" width="960" height="386" role="img">',
             '<title>Historical indication documentation by anticoagulant</title>',
             '<rect width="960" height="386" rx="16" fill="#102a43"/>',
             '<g font-family="Arial, sans-serif" fill="#f3f8ff">',
             '<text x="32" y="42" font-size="24" font-weight="bold">Missing or noninformative indication</text>',
             '<text x="928" y="42" text-anchor="end" fill="#70e0ce" font-size="18">2004–2025</text>',
             '<g font-size="15" fill="#becee1"><text x="32" y="83">AGENT</text>',
             '<text x="210" y="83">SHARE OF PRIMARY-SUSPECT OBSERVATIONS</text>',
             '<text x="928" y="83" text-anchor="end">C4 / TOTAL</text></g>']
    for i, (agent, n, missing) in enumerate(data):
        y = 104 + 46 * i
        parts.append(f'<g font-size="19"><text x="32" y="{y+17}">{escape(agent.title())}</text>'
                     f'<rect x="210" y="{y}" width="420" height="20" rx="5" fill="#284865"/>'
                     f'<rect x="210" y="{y}" width="{420*missing/n:.2f}" height="20" rx="5" fill="#59d6c1"/>'
                     f'<text x="721" y="{y+17}" text-anchor="end" font-weight="bold">{missing/n:.2%}</text>'
                     f'<text x="928" y="{y+17}" text-anchor="end">{missing:,} / {n:,}</text></g>')
    parts.append('<text x="32" y="363" fill="#becee1" font-size="16">Full bar = 100% · Historical C4 definition · Report–agent observations</text></g></svg>')
    return "\n".join(parts) + "\n"


def main():
    readme = (ROOT / "README.md").read_text(encoding="utf8")
    for link in re.findall(r"\]\(([^)]+)\)", readme):
        if link.startswith("#"):
            anchors = {re.sub(r"[^\w -]", "", h.lower()).replace(" ", "-")
                       for h in re.findall(r"^## (.+)$", readme, re.M)}
            check(link[1:] in anchors, link)
        elif not link.startswith("https://"):
            check((ROOT / link).exists() or (link == "docs/indication-profile.svg" and "--write" in sys.argv), link)
    quarters = rows("manifests/FDA_QUARTER_ARCHIVES.csv")
    check(len(quarters) == 88 and {r["quarter"] for r in quarters} ==
          {f"{y}Q{q}" for y in range(2004, 2026) for q in range(1, 5)}, "Quarter coverage")
    data = [(r["agent"], int(r["total_PS_units"]), int(r["missing_C4"]))
            for r in rows("data/aggregated/TABLE03_INDICATION_MISSINGNESS.csv")]
    check(len(data) == len(set(a for a, _, _ in data)) == 5, "Agent coverage")
    total = sum(n for _, n, _ in data)
    missing = sum(k for _, _, k in data)
    check(f"{missing:,} of {total:,}" in readme and f"{missing/total:.2%}" in readme.lower(), "Pooled headline")
    for a, n, k in data:
        check(f"{a.lower()} {k/n:.2%}" in readme.lower(), "Chart alternative text")
    files = rows("manifests/recovered.csv")
    check({ROOT / r["destination"] for r in files} ==
          {p for p in (ROOT / "src/recovered").iterdir() if p.is_file()}, "Recovery inventory")
    functions = modules = sql = 0
    for row in files:
        path = ROOT / row["destination"]
        check(hashlib.sha256(path.read_bytes()).hexdigest() == row["sha256"], str(path))
        if path.suffix == ".py":
            names = [node.name for node in ast.parse(path.read_bytes()).body
                     if isinstance(node, ast.FunctionDef) and node.name != "configure"]
            check(row["transformation"] == "AST identical: " + " ".join(names), path.name)
            functions += len(names)
            modules += 1
        elif path.suffix == ".sql":
            sql += 1
    check((len(files), functions, modules, sql) == (22, 47, 19, 3), "Recovery totals")
    target = ROOT / "docs/indication-profile.svg"
    output = chart(data).encode()
    if sys.argv[1:] == ["--write"]:
        target.write_bytes(output)
    check(target.read_bytes() == output, "Regenerate the indication profile")
    print("README local links, public aggregates, chart and recovered file evidence agree")


if __name__ == "__main__":
    main()
