"""Recovered from final_publication_integration.py. No project I/O at import."""
import numpy as np
from statsmodels.stats.proportion import proportion_confint

def wilson(k,n):

    if n <= 0:
        return np.nan,np.nan

    if not 0 <= k <= n:
        raise ValueError("Invalid event count")

    lo,hi = proportion_confint(
        count=int(k),
        nobs=int(n),
        alpha=0.05,
        method="wilson"
    )

    return (
        0.0 if k==0 else float(lo),
        1.0 if k==n else float(hi)
    )
