"""Recovered from master_final_r5a.py. No project I/O at import."""
SUPPORT_RESULTS = []

AGENTS = [
    "APIXABAN",
    "DABIGATRAN",
    "EDOXABAN",
    "RIVAROXABAN",
    "WARFARIN"
]


def support_table(frame, outcome, label):

    cells = (
        frame.groupby(
            ["agent", "archive_period"],
            observed=True
        )[outcome]
        .agg(["size", "sum"])
        .reset_index()
        .rename(columns={
            "size": "population",
            "sum": "events"
        })
    )

    cells["nonevents"] = (
        cells["population"] - cells["events"]
    )

    cells["analysis"] = label
    cells["outcome"] = outcome

    return cells


def qualify_support(
    frame,
    outcome,
    label,
    min_events,
    min_nonevents=10,
    min_population=100
):

    cells = support_table(
        frame,
        outcome,
        label
    )

    eligible_periods = []

    for period, group in cells.groupby(
        "archive_period",
        observed=True
    ):

        present = set(group["agent"])

        qualified = (
            present == set(AGENTS)
            and (
                group["population"]
                >= min_population
            ).all()
            and (
                group["events"]
                >= min_events
            ).all()
            and (
                group["nonevents"]
                >= min_nonevents
            ).all()
        )

        if qualified:
            eligible_periods.append(str(period))

    subset = frame.loc[
        frame["archive_period"].isin(
            eligible_periods
        )
    ].copy()

    SUPPORT_RESULTS.append({
        "analysis": label,
        "outcome": outcome,
        "minimum_events": min_events,
        "minimum_nonevents": min_nonevents,
        "minimum_population": min_population,
        "original_n": len(frame),
        "eligible_n": len(subset),
        "periods": ";".join(eligible_periods),
        "status": (
            "ELIGIBLE"
            if len(subset)
            else "NO_COMMON_SUPPORT"
        )
    })

    return subset, eligible_periods
