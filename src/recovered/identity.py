"""Recovered from master_final_six_alias_authentication.py. No project I/O at import."""
import re

def norm(value):

    return " ".join(
        str(value or "").upper().split()
    )


def exact_term(text, term):

    return bool(
        re.search(
            r"(?<![A-Z0-9])"
            + re.escape(norm(term))
            + r"(?![A-Z0-9])",
            norm(text)
        )
    )
