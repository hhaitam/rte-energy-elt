import hashlib
import json
from datetime import datetime
from typing import Any

import psycopg

INSERT_SQL = """
    INSERT INTO raw_eco2mix (dataset, date_heure, payload, record_hash, run_id)
    VALUES (%s, %s, %s, %s, %s)
    ON CONFLICT (dataset, date_heure, record_hash) DO NOTHING
"""


def record_hash(record: dict[str, Any]) -> str:
    """Same content, same hash, whatever the key order."""
    canonical = json.dumps(record, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(canonical.encode()).hexdigest()


def load_raw(conn: psycopg.Connection, dataset: str, records: list[dict[str, Any]], run_id: int) -> int:
    """Store the records as published. Returns how many were new or changed."""
    rows = []
    for r in records:
        if not r.get("date_heure"):
            raise ValueError(f"record without date_heure: {r}")
        rows.append((dataset, datetime.fromisoformat(r["date_heure"]), json.dumps(r, ensure_ascii=False),
                     record_hash(r), run_id))
    with conn.cursor() as cur:
        before = cur.execute("SELECT count(*) FROM raw_eco2mix WHERE dataset = %s", (dataset,)).fetchone()[0]
        cur.executemany(INSERT_SQL, rows)
        after = cur.execute("SELECT count(*) FROM raw_eco2mix WHERE dataset = %s", (dataset,)).fetchone()[0]
    return after - before
