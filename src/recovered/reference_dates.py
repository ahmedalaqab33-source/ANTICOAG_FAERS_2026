"""Recovered from master_final_manuscript_reference_validation.py. No project I/O at import."""


def metadata_years(message):

    years = set()

    for field in [
        "published",
        "published-print",
        "published-online",
        "issued"
    ]:

        parts = (
            message.get(field, {})
            .get("date-parts", [])
        )

        for part in parts:

            if part:

                years.add(
                    str(part[0])
                )

    return sorted(years)
