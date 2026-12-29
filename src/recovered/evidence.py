"""Recovered from authenticate_evidence.py. No project I/O at import."""
QC = []

def check(name, condition):
    status = "PASS" if condition else "FAIL"

    QC.append({
        "check": name,
        "status": status
    })

    print(status, "|", name, flush=True)

    if not condition:
        raise RuntimeError(name)


def rows_from_sheet(ws):
    values = list(ws.values)
    headers = list(values[0])

    check(
        "Unique headers: " + ws.title,
        len(headers) == len(set(headers))
    )

    return [
        dict(zip(headers, row))
        for row in values[1:]
        if any(v is not None for v in row)
    ]
