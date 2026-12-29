"""Recovered from master_final_r5b.py. No project I/O at import."""


AGENTS = [
    "APIXABAN",
    "DABIGATRAN",
    "EDOXABAN",
    "RIVAROXABAN",
    "WARFARIN"
]


AGENT_TERM = (
    'C(agent, Treatment(reference="WARFARIN"))'
)


PERIOD_TERM = (
    'C(archive_period, Treatment(reference="2017_2020"))'
)


SEX_TERM = (
    'C(sex_group, Treatment(reference="F"))'
)


REGION_TERM = (
    'C(reporter_region, Treatment(reference="US"))'
)


def common_periods(
    frame,
    outcome,
    minimum_events=10
):
    cells = (
        frame.groupby(
            ["archive_period", "agent"],
            observed=True
        )[outcome]
        .agg(["size", "sum"])
        .reset_index()
    )

    cells["nonevents"] = (
        cells["size"] - cells["sum"]
    )

    periods = []

    for period, group in cells.groupby(
        "archive_period",
        observed=True
    ):
        if (
            set(group["agent"]) == set(AGENTS)
            and (group["size"] >= 100).all()
            and (group["sum"] >= minimum_events).all()
            and (group["nonevents"] >= 10).all()
        ):
            periods.append(period)

    return periods


def make_formula(
    frame,
    outcome,
    age_mode="none",
    interaction=False
):
    terms = [AGENT_TERM]

    if frame["archive_period"].nunique() > 1:
        if interaction:
            terms[0] += " * " + PERIOD_TERM
        else:
            terms.append(PERIOD_TERM)

    if frame["sex_group"].nunique() > 1:
        terms.append(SEX_TERM)

    if frame["reporter_region"].nunique() > 1:
        terms.append(REGION_TERM)

    if age_mode == "continuous":
        terms.append("age_years")

    elif age_mode == "category":
        terms.append(
            'C(age_group, Treatment(reference="65_74"))'
        )

    elif age_mode == "spline":
        terms.append(
            "bs(age_years, df=4, degree=3)"
        )

    return outcome + " ~ " + " + ".join(terms)
