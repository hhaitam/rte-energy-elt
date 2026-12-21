from datetime import datetime, timedelta, timezone

import pytest

from conftest import quarter_hour
from rte_elt import ingest as ingest_module
from rte_elt.ingest import LOOKBACK, incremental_start, ingest, ingest_incremental
from rte_elt.source import SourceError

UTC = timezone.utc


def test_first_run_loads_everything():
    assert incremental_start(None, timedelta(days=3)) is None


def test_next_run_starts_a_margin_before_the_last_value():
    last = datetime(2026, 12, 21, 13, 15, tzinfo=UTC)
    assert incremental_start(last, timedelta(days=3)) == datetime(2026, 12, 18, 13, 15, tzinfo=UTC)


@pytest.fixture
def source(monkeypatch):
    """Replace the API: returns the given records and remembers each requested window."""
    state = {"records": [], "windows": []}

    def fetch(dataset, start=None, end=None):
        state["windows"].append((dataset, start, end))
        if isinstance(state["records"], Exception):
            raise state["records"]
        return state["records"]

    monkeypatch.setattr(ingest_module, "fetch_window", fetch)
    return state


def test_successful_run_is_recorded(db, source):
    source["records"] = [quarter_hour("2026-12-21T13:00:00+00:00"), quarter_hour("2026-12-21T13:15:00+00:00")]
    assert ingest("realtime") == (2, 2)
    assert ingest("realtime") == (2, 0)

    runs = db.execute("SELECT status, rows_fetched, rows_inserted FROM ingestion_runs ORDER BY run_id").fetchall()
    assert runs == [("success", 2, 2), ("success", 2, 0)]


def test_failed_run_is_recorded_and_loads_nothing(db, source):
    source["records"] = SourceError("API down")
    with pytest.raises(SourceError):
        ingest("realtime")

    status, error = db.execute("SELECT status, error FROM ingestion_runs").fetchone()
    assert (status, error) == ("failed", "SourceError: API down")
    assert db.execute("SELECT count(*) FROM raw_eco2mix").fetchone()[0] == 0


def test_a_bad_record_rolls_back_the_whole_batch(db, source):
    source["records"] = [quarter_hour("2026-12-21T13:00:00+00:00"), {"consommation": 1}]
    with pytest.raises(ValueError):
        ingest("realtime")
    assert db.execute("SELECT count(*) FROM raw_eco2mix").fetchone()[0] == 0


def test_incremental_run_ignores_forecast_only_rows(db, source):
    source["records"] = [
        quarter_hour("2026-12-21T13:00:00+00:00"),
        quarter_hour("2026-12-21T13:15:00+00:00", consommation=None),  # forecast, not measured yet
    ]
    ingest_incremental("realtime")
    ingest_incremental("realtime")

    first, second = source["windows"]
    assert first == ("realtime", None, None)
    assert second[1] == datetime(2026, 12, 21, 13, 0, tzinfo=UTC) - LOOKBACK["realtime"]
