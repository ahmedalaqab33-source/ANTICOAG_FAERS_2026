"""Recovered from integrated_review.py. No project I/O at import."""
CON = None  # Bind a caller-owned DuckDB connection first.

def require_columns(table, expected):
    available = {
        row[0].lower()
        for row in CON.execute(
            """
            SELECT column_name
            FROM information_schema.columns
            WHERE lower(table_schema) = 'main'
              AND lower(table_name) = lower(?)
            """,
            [table],
        ).fetchall()
    }

    missing = [
        name for name in expected
        if name.lower() not in available
    ]

    if missing:
        raise RuntimeError(
            f"Missing columns in {table}: {', '.join(missing)}"
        )
