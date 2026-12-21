import logging
from datetime import datetime, timedelta, timezone

import psycopg

from rte_elt.config import CONN_STR
from rte_elt.load import load_raw
from rte_elt.source import fetch_window

log = logging.getLogger(__name__)

# How far back each run reloads, to pick up RTE's corrections. Real-time values are
# revised within days; consolidated values become definitive the following year.
LOOKBACK = {"realtime": timedelta(days=3), "consolidated": timedelta(days=400)}


def incremental_start(watermark: datetime | None, lookback: timedelta) -> datetime | None:
    """Where the next run starts: a margin before the last value loaded, or everything on a first run."""
    return None if watermark is None else watermark - lookback


def watermark(conn: psycopg.Connection, dataset: str) -> datetime | None:
    """Latest quarter hour with a measured consumption (forecast-only rows don't count)."""
    return conn.execute(
        "SELECT max(date_heure) FROM raw_eco2mix WHERE dataset = %s AND payload->>'consommation' IS NOT NULL",
        (dataset,),
    ).fetchone()[0]


def ingest(dataset: str, start: datetime | None = None, end: datetime | None = None) -> tuple[int, int]:
    """Fetch [start, end) and load it, recording the run. Returns (rows fetched, rows new or changed)."""
    with psycopg.connect(CONN_STR, autocommit=True) as conn:
        run_id = conn.execute(
            "INSERT INTO ingestion_runs (dataset, window_start, window_end, status)"
            " VALUES (%s, %s, %s, 'running') RETURNING run_id",
            (dataset, start, end),
        ).fetchone()[0]
        try:
            records = fetch_window(dataset, start, end)
            with conn.transaction():
                inserted = load_raw(conn, dataset, records, run_id)
        except Exception as e:
            conn.execute(
                "UPDATE ingestion_runs SET status = 'failed', finished_at = now(), error = %s WHERE run_id = %s",
                (f"{type(e).__name__}: {e}", run_id),
            )
            raise
        conn.execute(
            "UPDATE ingestion_runs SET status = 'success', finished_at = now(), rows_fetched = %s,"
            " rows_inserted = %s WHERE run_id = %s",
            (len(records), inserted, run_id),
        )
    log.info("%s run %d: %d fetched, %d new or changed", dataset, run_id, len(records), inserted)
    return len(records), inserted


def ingest_incremental(dataset: str) -> tuple[int, int]:
    with psycopg.connect(CONN_STR) as conn:
        start = incremental_start(watermark(conn, dataset), LOOKBACK[dataset])
    return ingest(dataset, start)


def backfill(from_year: int, to_year: int) -> None:
    """Load the consolidated history one year per call, to keep each answer small."""
    for year in range(from_year, to_year + 1):
        ingest("consolidated", datetime(year, 1, 1, tzinfo=timezone.utc), datetime(year + 1, 1, 1, tzinfo=timezone.utc))
