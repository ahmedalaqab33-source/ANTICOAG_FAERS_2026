"""Recovered from master_final_r5d.py. No project I/O at import."""
import math
import numpy as np

def independent_holm(log_p):
    values = np.asarray(log_p, dtype=float)

    if (
        values.ndim != 1 or
        len(values) == 0 or
        not np.isfinite(values).all() or
        (values > 0).any()
    ):
        raise ValueError("Invalid log probabilities")

    order = sorted(
        range(len(values)),
        key=lambda i: values[i]
    )

    result = np.empty(len(values))
    running = -math.inf
    m = len(values)

    for rank, index in enumerate(order):
        candidate = min(
            0.0,
            values[index] + math.log(m - rank)
        )

        running = max(running, candidate)
        result[index] = running

    return result


def max_error(a, b):
    return float(
        np.max(
            np.abs(
                np.asarray(a, dtype=float) -
                np.asarray(b, dtype=float)
            )
        )
    )


def format_p(log_p):
    if log_p < math.log(1e-300):
        return "<1e-300"

    return f"{math.exp(log_p):.10g}"
