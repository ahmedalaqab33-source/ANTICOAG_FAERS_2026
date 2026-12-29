"""Recovered from stat_py.py. No project I/O at import."""
import math

def holm(p):
    m = len(p); order = sorted(range(m), key=lambda i: p[i]); adj = [0.0] * m; run = 0.0
    for rank, i in enumerate(order):
        run = max(run, min(1.0, (m - rank) * p[i])); adj[i] = run
    return adj


def bonferroni(p):
    return [min(1.0, x * len(p)) for x in p]


def bh(p):
    m = len(p); order = sorted(range(m), key=lambda i: p[i], reverse=True); adj = [0.0] * m; run = 1.0
    for k, i in enumerate(order):
        rank = m - k
        run = min(run, p[i] * m / rank); adj[i] = min(1.0, run)
    return adj


def quantile7(xs, p):
    s = sorted(xs); n = len(s); h = (n - 1) * p
    lo = math.floor(h); hi = min(lo + 1, n - 1)
    return s[lo] + (h - lo) * (s[hi] - s[lo])
