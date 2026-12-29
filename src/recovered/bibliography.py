"""Recovered from master_direct_scientific_resolution.py. No project I/O at import."""
import re

def normalize_doi(value):
    value = str(value).strip()

    value = re.sub(
        r"^https?://(?:dx\.)?doi\.org/",
        "",
        value,
        flags=re.I
    )

    return value.rstrip(".").lower()
