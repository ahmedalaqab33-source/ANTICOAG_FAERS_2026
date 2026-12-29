"""Recovered from s02_ingest_quarters.py. No project I/O at import."""


def header_cols(path):
    with open(path, "rb") as f:
        h = f.readline()
    h = h.decode("utf-8", errors="replace").replace("﻿", "").replace("ï»¿", "").rstrip("\r\n")
    cols = [c.strip().lower() for c in h.split("$")]
    while cols and cols[-1] == "":
        cols.pop()
    return cols


def count_lines(path):
    n, last = 0, b""
    with open(path, "rb") as f:
        while True:
            b = f.read(1 << 24)
            if not b:
                break
            n += b.count(b"\n"); last = b[-1:]
    return n + (1 if last not in (b"\n", b"") else 0)
