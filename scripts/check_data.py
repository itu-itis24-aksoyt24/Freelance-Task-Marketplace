"""Read-only audits of business rules that ordinary foreign keys cannot enforce."""

import re, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.db import transaction

source = (Path(__file__).resolve().parents[1] / "sql/004_data_audit.sql").read_text(encoding="utf-8")
queries = [q.strip() for q in re.sub(r"--[^\n]*", "", source).split(";") if q.strip()]
failures = 0
with transaction() as cur:
    for i, query in enumerate(queries):
        cur.execute(query)
        rows = cur.fetchall()
        print(f"Audit {chr(65+i)}: " + ("PASS" if not rows else f"FAIL {rows}"))
        failures += bool(rows)
if failures:
    raise SystemExit(1)
print(f"All {len(queries)} consistency audits passed.")
