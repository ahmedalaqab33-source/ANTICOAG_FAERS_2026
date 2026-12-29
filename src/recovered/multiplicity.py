"""Recovered from master_final_r5c_r2.py. No project I/O at import."""
import numpy as np

def holm_log(log_p):
    values = np.asarray(log_p, dtype=float)

    if not np.isfinite(values).all():
        raise RuntimeError("Invalid log p-values")

    order = np.argsort(values)
    sorted_values = values[order]

    adjusted = np.minimum(
        0.0,
        sorted_values +
        np.log(np.arange(len(values), 0, -1))
    )

    adjusted = np.maximum.accumulate(adjusted)

    result = np.empty_like(adjusted)
    result[order] = adjusted

    return result


def agent_from_term(term):
    return str(term).split("[T.")[-1].rstrip("]")
