import csv
import hashlib
import importlib.util
import json
import math
import platform
import sys

from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

# =====================================================================
# MODULE 01 - CONFIGURATION
# =====================================================================

ROOT = Path(sys.argv[1]).resolve(strict=True)
OUT = Path(sys.argv[2]).resolve(strict=True)

if ROOT == OUT or ROOT in OUT.parents:
    raise RuntimeError("Unsafe output path")

for name in [
    "01_VERIFICATION",
    "02_DESCRIPTIVE_RESULTS",
    "03_TABLES",
    "04_FIGURES",
    "05_MANUSCRIPT",
    "06_QUALITY_CONTROL",
    "07_LOGS",
    "08_FINAL_HANDOVER",
]:
    (OUT / name).mkdir(exist_ok=False)

DATA = ROOT / "08_PUBLICATION_ARTIFACTS" / "FIGURE_DATA_R04"

SOURCES = {
    "flow": DATA / "FIG01_PLOT_DATA.csv",
    "trends": DATA / "FIG02_PLOT_DATA.csv",
    "heatmap": DATA / "FIG03_HEATMAP_PLOT_DATA.csv",
    "missing": DATA / "FIG03_OVERALL_MISSINGNESS.csv",
    "period": DATA / "FIG03_PERIOD_MISSINGNESS.csv",
    "policies": DATA / "FIG04_CONCEPTUAL_POLICY_REGISTER.csv",
}

AGENTS = [
    "WARFARIN",
    "RIVAROXABAN",
    "APIXABAN",
    "DABIGATRAN",
    "EDOXABAN",
]

COLORS = {
    "WARFARIN": "#374151",
    "RIVAROXABAN": "#0072B2",
    "APIXABAN": "#009E73",
    "DABIGATRAN": "#D55E00",
    "EDOXABAN": "#CC79A7",
}

QC = []
FIGURES = []

def require(condition, message):
    if not condition:
        raise RuntimeError(message)

def sha256(path):
    with path.open("rb") as handle:
        return hashlib.file_digest(
            handle, "sha256"
        ).hexdigest().upper()

def write_json(name, data):
    (OUT / name).write_text(
        json.dumps(data, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )

def read_csv(path):
    with path.open(
        encoding="utf-8-sig", newline=""
    ) as handle:
        return list(csv.DictReader(handle))

def write_csv(name, rows):
    require(bool(rows), f"Empty table: {name}")
    path = OUT / name
    with path.open(
        "w", newline="", encoding="utf-8-sig"
    ) as handle:
        writer = csv.DictWriter(
            handle, fieldnames=list(rows[0])
        )
        writer.writeheader()
        writer.writerows(rows)

def integer(value):
    result = int(value)
    require(result >= 0, "Negative count")
    return result

def add_qc(check, result, detail):
    QC.append({
        "check": check,
        "status": result,
        "detail": detail,
    })

# =====================================================================
# MODULE 02 - VERIFY SOURCE ARTIFACTS
# =====================================================================

print("START: SOURCE INTEGRITY")

manifest = read_csv(ROOT / "SHA256_MANIFEST.csv")

require(
    len(manifest) == 338,
    "Unexpected v1.6 manifest count"
)

entries = {}

for item in manifest:

    relative = item["relative_path"].replace("\\", "/")

    require(
        relative not in entries,
        "Duplicate manifest entry"
    )

    entries[relative] = item

verified = {}

for name, path in SOURCES.items():

    require(path.is_file(), f"Missing source: {path}")

    relative = path.relative_to(ROOT).as_posix()

    require(relative in entries, "Source absent from manifest")

    expected = entries[relative]

    actual = sha256(path)

    require(
        actual == expected["sha256"].upper(),
        f"Hash mismatch: {path}"
    )

    require(
        path.stat().st_size == int(expected["bytes"]),
        f"Size mismatch: {path}"
    )

    verified[name] = {
        "file": str(path),
        "sha256": actual,
        "bytes": path.stat().st_size,
        "status": "PASS",
    }

write_json(
    "01_VERIFICATION/SOURCE_INTEGRITY.json",
    verified
)

add_qc(
    "Historical aggregate input integrity",
    "PASS",
    f"{len(verified)}/{len(SOURCES)}"
)

# =====================================================================
# MODULE 03 - LOAD AND VALIDATE REAL AGGREGATE DATA
# =====================================================================

print("START: AGGREGATE DATA VALIDATION")

flow = read_csv(SOURCES["flow"])
trends = read_csv(SOURCES["trends"])
missing = read_csv(SOURCES["missing"])
heatmap = read_csv(SOURCES["heatmap"])
period = read_csv(SOURCES["period"])

require(bool(flow), "Empty flow table")
require(bool(trends), "Empty temporal data")
require(bool(missing), "Empty missingness table")
require(bool(heatmap), "Empty heatmap")

flow_counts = {}

for row in flow:

    require(
        row["stage"] not in flow_counts,
        "Duplicate flow stage"
    )

    flow_counts[row["stage"]] = integer(row["n"])

trend_keys = set()

for row in trends:

    require(row["agent"] in AGENTS, "Unexpected agent")

    key = (row["agent"], int(row["fda_year"]))

    require(
        key not in trend_keys,
        f"Duplicate agent/year: {key}"
    )

    trend_keys.add(key)

    n_any = integer(row["n_any_role"])
    n_ps = integer(row["n_ps"])
    n_suspect = integer(row["n_suspect"])

    require(
        n_ps <= n_suspect <= n_any,
        f"Invalid exposure counts: {key}"
    )

missing_summary = []

missing_agents = set()

for row in missing:

    agent = row["agent"]

    require(agent in AGENTS, "Unexpected missingness agent")
    require(agent not in missing_agents, "Duplicate missingness agent")

    missing_agents.add(agent)

    n = integer(row["total_ps_units"])
    m = integer(row["missing_C4"])
    observed = integer(row["non_C4"])

    require(n > 0, "Zero missingness denominator")
    require(m + observed == n, "Missingness reconciliation failed")

    pct = 100 * m / n

    require(
        math.isclose(
            pct,
            float(row["missing_C4_pct"]),
            abs_tol=0.001
        ),
        "Historical missingness percentage mismatch"
    )

    missing_summary.append({
        "agent": agent,
        "total_PS_units": n,
        "missing_C4": m,
        "non_C4": observed,
        "missing_C4_percent": round(pct, 6),
        "non_C4_percent": round(100 - pct, 6),
        "scope": "HISTORICAL_DESCRIPTIVE",
    })

require(
    missing_agents == set(AGENTS),
    "Missing study-agent coverage"
)

add_qc(
    "Missingness count and denominator reconciliation",
    "PASS",
    "All five agents"
)

add_qc(
    "Temporal count ordering",
    "PASS",
    f"{len(trends)} agent-year rows"
)

# =====================================================================
# MODULE 04 - DESCRIPTIVE TABLES
# =====================================================================

print("START: DESCRIPTIVE ANALYSIS")

write_csv(
    "03_TABLES/TABLE01_DATA_FLOW.csv",
    [
        {
            "stage": row["stage"],
            "count": integer(row["n"]),
            "scope": "HISTORICAL_DESCRIPTIVE",
        }
        for row in flow
    ]
)

write_csv(
    "03_TABLES/TABLE02_TEMPORAL_REPORTING.csv",
    trends
)

missing_summary.sort(
    key=lambda row: row["missing_C4_percent"],
    reverse=True
)

write_csv(
    "03_TABLES/TABLE03_INDICATION_MISSINGNESS.csv",
    missing_summary
)

total_n = sum(
    row["total_PS_units"]
    for row in missing_summary
)

total_missing = sum(
    row["missing_C4"]
    for row in missing_summary
)

pooled_pct = 100 * total_missing / total_n

# This is a pooled agent-unit percentage.
# It must not be called a unique-report percentage.

summary = {
    "analysis_type": "HISTORICAL_DESCRIPTIVE_AGGREGATES",
    "number_of_agents": len(missing_summary),
    "pooled_agent_PS_units": total_n,
    "pooled_missing_C4_units": total_missing,
    "pooled_agent_unit_missingness_percent": pooled_pct,
    "highest_missingness_agent": missing_summary[0],
    "lowest_missingness_agent": missing_summary[-1],
    "absolute_missingness_gap_percentage_points":
        missing_summary[0]["missing_C4_percent"]
        - missing_summary[-1]["missing_C4_percent"],
    "confirmatory_analysis": False,
    "independent_unique_report_denominator": False,
}

write_json(
    "02_DESCRIPTIVE_RESULTS/DESCRIPTIVE_SUMMARY.json",
    summary
)

# =====================================================================
# MODULE 05 - FIGURE INPUT VALIDATION
# =====================================================================

period_order = sorted({
    row["period_label"]
    for row in heatmap
})

heatmap_values = {}
heatmap_na = set()
heatmap_seen = set()
heatmap_small = set()


for row in heatmap:

    agent = row["agent"]
    label = row["period_label"]

    require(agent in AGENTS, "Unexpected heatmap agent")
    grid_key = (agent, label)

    require(
        grid_key not in heatmap_seen,
        "Duplicate heatmap grid cell"
    )

    heatmap_seen.add(grid_key)

    role = row["role_scope"].strip()

    if role == "":

        require(
            grid_key in {
                ("EDOXABAN", "2004-2009"),
                ("EDOXABAN", "2010-2012"),
            },
            "Unexpected unavailable stratum"
        )

        require(
            row["label"] == "No stratum",
            "Unexpected missing-stratum label"
        )

        require(
            all(
                not row[field].strip()
                for field in [
                    "n_units",
                    "h_effectively_missing_C4",
                    "missing_pct",
                ]
            ),
            "Unavailable stratum contains numerical data"
        )

        heatmap_na.add(grid_key)

        continue

    require(role == "PS", f"Unexpected role scope: {role}")

    require(
        row["dimension"] == "period",
        "Unexpected heatmap dimension"
    )

    if row["small_denominator"].strip().upper() == "TRUE":
        heatmap_small.add(grid_key)


    key = (agent, label)

    require(
        key not in heatmap_values,
        "Duplicate heatmap cell"
    )

    n = integer(row["n_units"])
    m = integer(row["h_effectively_missing_C4"])

    require(n > 0 and m <= n, "Invalid heatmap denominator")

    pct = 100 * m / n

    require(
        math.isclose(
            pct,
            float(row["missing_pct"]),
            abs_tol=0.001
        ),
        "Heatmap percentage mismatch"
    )

    heatmap_values[key] = (pct, n)

require(
    len(heatmap_values) == 23,
    "Unexpected valid-stratum count"
)

require(
    len(heatmap_na) == 2,
    "Unexpected unavailable-stratum count"
)

require(
    len(heatmap_seen) == 25,
    "Incomplete heatmap grid"
)

require(
    len(heatmap_small) == 3,
    "Unexpected small-denominator count"
)

period_index = {}

for row in period:

    require(
        row["role_scope"] == "PS",
        "Unexpected period-table role"
    )

    key = (row["agent"], row["stratum_level"])

    require(
        key not in period_index,
        "Duplicate period-table stratum"
    )

    n = integer(row["n_units"])
    m = integer(row["h_effectively_missing_C4"])

    require(n > 0 and m <= n, "Invalid period counts")

    period_index[key] = (100 * m / n, n)

require(
    period_index.keys() == heatmap_values.keys(),
    "Period and heatmap stratum sets differ"
)

for key, value in period_index.items():

    require(
        value[1] == heatmap_values[key][1]
        and math.isclose(
            value[0],
            heatmap_values[key][0],
            abs_tol=1e-8
        ),
        f"Period and heatmap values differ: {key}"
    )

add_qc(
    "Heatmap count reconciliation",
    "PASS",
    "23 valid PS strata, 2 unavailable strata"
)

add_qc(
    "Independent period-table reconciliation",
    "PASS",
    "23/23 aggregate strata matched"
)

add_qc(
    "Small-denominator disclosure",
    "PASS",
    "Three flagged strata"
)

write_json(
    "02_DESCRIPTIVE_RESULTS/HEATMAP_VALIDATION.json",
    {
        "grid_cells": 25,
        "valid_ps_strata": 23,
        "unavailable_strata": [
            list(key) for key in sorted(heatmap_na)
        ],
        "small_denominator_strata": [
            list(key) for key in sorted(heatmap_small)
        ],
        "period_table_reconciled": True,
        "missing_strata_imputed": False,
    }
)


# =====================================================================
# MODULE 06 - PUBLICATION GRAPHICS
# =====================================================================

graphics_available = (
    importlib.util.find_spec("matplotlib") is not None
    and importlib.util.find_spec("numpy") is not None
)

if graphics_available:

    import matplotlib

    matplotlib.use("Agg")

    import matplotlib.pyplot as plt
    import numpy as np

    from matplotlib.ticker import (
        FuncFormatter,
        PercentFormatter,
    )

    plt.rcParams.update({
        "font.family": "DejaVu Sans",
        "font.size": 10,
        "axes.titlesize": 12,
        "axes.labelsize": 10,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "figure.dpi": 150,
        "savefig.dpi": 600,
        "pdf.fonttype": 42,
        "svg.fonttype": "none",
        "axes.unicode_minus": True,
    })

    def export(fig, name, caption):

        paths = []

        for ext in ["pdf", "svg", "png", "tiff"]:

            path = OUT / "04_FIGURES" / f"{name}.{ext}"

            fig.savefig(
                path,
                dpi=600,
                bbox_inches="tight",
                facecolor="white",
            )

            require(
                path.stat().st_size > 0,
                f"Empty figure: {path}"
            )

            paths.append(str(path.relative_to(OUT)))

        FIGURES.append({
            "figure": name,
            "caption": caption,
            "files": paths,
            "evidence_scope": "HISTORICAL_DESCRIPTIVE",
        })

        plt.close(fig)

        print("FIGURE:", name)

    # -----------------------------------------------------------------
    # FIGURE 01 - DATA FLOW
    # -----------------------------------------------------------------

    fig, ax = plt.subplots(figsize=(10, 6))

    labels = [row["stage"] for row in flow]
    values = [integer(row["n"]) for row in flow]

    bars = ax.barh(
        range(len(labels)),
        values,
        color="#356A85",
        height=0.66,
    )

    ax.set_yticks(range(len(labels)), labels)
    ax.invert_yaxis()

    ax.set_xlabel("Recorded count")

    ax.xaxis.set_major_formatter(
        FuncFormatter(lambda value, _: f"{value/1e6:.1f}M")
    )

    ax.set_xlim(0, max(values) * 1.28)

    for bar, n in zip(bars, values):

        ax.text(
            n + max(values) * 0.012,
            bar.get_y() + bar.get_height()/2,
            f"{n:,}",
            va="center",
            fontsize=9,
        )

    ax.grid(axis="x", alpha=0.18)

    ax.set_title(
        "Historical FAERS data-processing counts",
        loc="left",
        fontweight="bold",
    )

    fig.text(
        0.01, 0.01,
        "Stages have different analytical meanings; "
        "counts are not all sequential exclusions.",
        fontsize=8,
    )

    export(
        fig,
        "FIGURE01_DATA_FLOW",
        "Historical data-processing counts from the verified "
        "v1.6 aggregate artifact."
    )

    # -----------------------------------------------------------------
    # FIGURE 02 - LONGITUDINAL PS REPORTING
    # -----------------------------------------------------------------

    fig, ax = plt.subplots(figsize=(10, 5.5))

    groups = defaultdict(list)

    for row in trends:
        groups[(row["agent"], row["line_group"])].append(row)

    labelled = set()

    for (agent, segment), rows in groups.items():

        rows = sorted(
            rows,
            key=lambda item: int(item["fda_year"])
        )

        label = agent.title() if agent not in labelled else None

        ax.plot(
            [int(row["fda_year"]) for row in rows],
            [integer(row["n_ps"]) for row in rows],
            color=COLORS[agent],
            linewidth=1.8,
            marker="o",
            markersize=3,
            label=label,
        )

        labelled.add(agent)

    ax.set_xlabel("FDA receipt year")
    ax.set_ylabel("Primary-suspect units")

    ax.legend(frameon=False, ncol=3)

    ax.grid(axis="y", alpha=0.2)

    ax.set_title(
        "Longitudinal anticoagulant reporting",
        loc="left",
        fontweight="bold",
    )

    fig.text(
        0.01, 0.01,
        "Historical FDA-year summaries, not the SAP "
        "source-archive-quarter primary population.",
        fontsize=8,
    )

    export(
        fig,
        "FIGURE02_TEMPORAL_REPORTING",
        "Annual historical primary-suspect reporting units. "
        "Reporting counts do not measure incidence."
    )

    # -----------------------------------------------------------------
    # FIGURE 03 - DRUG-SPECIFIC MISSINGNESS
    # -----------------------------------------------------------------

    fig, ax = plt.subplots(figsize=(9, 5))

    labels = [
        row["agent"].title()
        for row in missing_summary
    ]

    rates = [
        row["missing_C4_percent"]
        for row in missing_summary
    ]

    colors = [
        COLORS[row["agent"]]
        for row in missing_summary
    ]

    bars = ax.barh(
        labels,
        rates,
        color=colors,
        height=0.6,
    )

    ax.invert_yaxis()
    ax.set_xlim(0, 100)

    ax.xaxis.set_major_formatter(
        PercentFormatter(xmax=100)
    )

    ax.set_xlabel("Effectively missing indication (C4)")

    for bar, row in zip(bars, missing_summary):

        ax.text(
            row["missing_C4_percent"] + 1,
            bar.get_y() + bar.get_height()/2,
            f'{row["missing_C4_percent"]:.1f}%'
            f'  (n={row["total_PS_units"]:,})',
            va="center",
            fontsize=9,
        )

    ax.grid(axis="x", alpha=0.18)

    ax.set_title(
        "Drug-specific indication missingness",
        loc="left",
        fontweight="bold",
    )

    export(
        fig,
        "FIGURE03_INDICATION_MISSINGNESS",
        "Proportion of effectively missing indications among "
        "historical primary-suspect agent units."
    )

    # -----------------------------------------------------------------
    # FIGURE 04 - MISSINGNESS HEATMAP
    # -----------------------------------------------------------------

    matrix = np.full(
        (len(AGENTS), len(period_order)),
        np.nan
    )

    for i, agent in enumerate(AGENTS):

        for j, label in enumerate(period_order):

            if (agent, label) in heatmap_values:

                matrix[i, j] = heatmap_values[
                    (agent, label)
                ][0]

    fig, ax = plt.subplots(figsize=(12, 5))

    cmap = plt.get_cmap("YlGnBu").copy()
    cmap.set_bad("#E5E7EB")

    image = ax.imshow(
        np.ma.masked_invalid(matrix),
        cmap=cmap,
        vmin=0,
        vmax=100,
        aspect="auto",
    )

    ax.set_xticks(
        range(len(period_order)),
        period_order,
        rotation=25,
        ha="right",
    )

    ax.set_yticks(
        range(len(AGENTS)),
        [agent.title() for agent in AGENTS],
    )

    for i, agent in enumerate(AGENTS):

        for j, label in enumerate(period_order):

            item = heatmap_values.get((agent, label))

            if item is None:
                annotation = "No stratum"
                color = "#555555"
            else:
                pct, n = item
                annotation = (
                    f"{pct:.1f}%\nn={n:,}"
                    + ("*" if (agent, label) in heatmap_small else "")
                )
                color = "white" if pct >= 60 else "#243746"

            ax.text(
                j, i,
                annotation,
                ha="center",
                va="center",
                fontsize=8,
                color=color,
            )

    cb = fig.colorbar(image, ax=ax, shrink=0.85)

    cb.set_label("Missing C4 (%)")

    ax.set_title(
        "Temporal heterogeneity in indication missingness",
        loc="left",
        fontweight="bold",
    )

    export(
        fig,
        "FIGURE04_MISSINGNESS_HEATMAP",
        "Historical indication missingness by study agent "
        "and calendar period. Cell denominators are displayed. "
        "No stratum indicates unavailable data, not zero missingness. "
        "An asterisk identifies a small denominator flagged "
        "in the original aggregate data."
    )

    add_qc(
        "Scientific figure export",
        "PASS",
        f"{len(FIGURES)} figures; four formats each"
    )

else:

    add_qc(
        "Scientific figure export",
        "PARTIAL",
        "matplotlib and/or numpy not installed. "
        "Descriptive tables completed."
    )

# =====================================================================
# MODULE 07 - MANUSCRIPT RESULTS TEXT
# =====================================================================

highest = missing_summary[0]
lowest = missing_summary[-1]

lines = [
    "# Historical descriptive results",
    "",
    "## Indication missingness",
    "",
    (
        "In the preserved historical aggregate data, "
        f"{total_missing:,} of {total_n:,} "
        "primary-suspect agent units had effectively "
        f"missing indications ({pooled_pct:.2f}%). "
        "This is a pooled agent-unit proportion and "
        "must not be interpreted as a unique-report "
        "proportion."
    ),
    "",
    (
        "Drug-specific missingness ranged from "
        f"{lowest['missing_C4_percent']:.2f}% "
        f"for {lowest['agent'].title()} to "
        f"{highest['missing_C4_percent']:.2f}% "
        f"for {highest['agent'].title()}."
    ),
    "",
    "## Interpretation",
    "",
    "Historical reporting distributions are descriptive. "
    "FAERS counts do not establish incidence, causality, "
    "comparative clinical safety, or comparative efficacy.",
    "",
    "## Confirmatory results",
    "",
    "Not calculated in this run. The original production "
    "authorization remains unresolved.",
    "",
    "These historical summaries must be reconciled with "
    "the final approved v1.1 population before insertion "
    "as final manuscript results.",
]

(OUT / "05_MANUSCRIPT" / "DESCRIPTIVE_RESULTS_DRAFT.md").write_text(
    "\n".join(lines),
    encoding="utf-8",
)

write_json(
    "05_MANUSCRIPT/FIGURE_CAPTIONS.json",
    FIGURES
)

# =====================================================================
# MODULE 08 - SOURCE PRESERVATION
# =====================================================================

for name, path in SOURCES.items():

    require(
        sha256(path) == verified[name]["sha256"],
        f"Source changed during execution: {path}"
    )

add_qc(
    "Checked historical sources preserved",
    "PASS",
    f"{len(SOURCES)}/{len(SOURCES)}"
)

write_csv(
    "06_QUALITY_CONTROL/QUALITY_CONTROL_REGISTER.csv",
    QC
)

# =====================================================================
# MODULE 09 - FINAL EXECUTION STATUS
# =====================================================================

status = {
    "project": "ANTICOAG-FAERS 2026",
    "stage": "MASTER_RESULTS_DESCRIPTIVE",
    "timestamp_utc": datetime.now(timezone.utc).isoformat(),
    "python_version": sys.version,
    "platform": platform.platform(),
    "author_acceptance":
        "INVESTIGATOR_REPORTED_ACCEPTANCE",
    "author_acceptance_independently_verified": False,
    "formal_production_authorization_verified": False,
    "source_artifacts_verified": len(verified),
    "descriptive_analysis_executed": True,
    "publication_tables": 3,
    "figures_generated": len(FIGURES),
    "figure_files_generated": sum(
        len(item["files"])
        for item in FIGURES
    ),
    "target_event_associations_calculated": False,
    "confirmatory_ROR_calculated": False,
    "paired_bootstrap_executed": False,
    "scientific_gate_promoted": False,
    "status":
        "DESCRIPTIVE_RESULTS_PASS"
        if graphics_available
        else "DESCRIPTIVE_RESULTS_PASS_GRAPHICS_PENDING",
    "publication_ready": False,
}

write_json(
    "08_FINAL_HANDOVER/MASTER_RESULTS_STATUS.json",
    status
)

print(json.dumps(summary, indent=2))
print(json.dumps(status, indent=2))

# =====================================================================
# MODULE 10 - GLOBAL OUTPUT MANIFEST
# =====================================================================

files = sorted(
    path for path in OUT.rglob("*")
    if path.is_file()
    and path.name != "SHA256_MANIFEST.csv"
)

manifest_rows = [
    {
        "relative_path": path.relative_to(OUT).as_posix(),
        "bytes": path.stat().st_size,
        "sha256": sha256(path),
    }
    for path in files
]

write_csv(
    "SHA256_MANIFEST.csv",
    manifest_rows
)

for row in manifest_rows:

    path = OUT / row["relative_path"]

    require(
        sha256(path) == row["sha256"]
        and path.stat().st_size == row["bytes"],
        f"Output integrity failure: {path}"
    )

print("OUTPUT INTEGRITY: PASS")
print("VERIFIED FILES:", len(manifest_rows))
print("OUTPUT DIRECTORY:", OUT)

