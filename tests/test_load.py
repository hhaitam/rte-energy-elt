import pytest

from conftest import quarter_hour
from rte_elt.load import load_raw, record_hash

A, B = "2026-12-21T13:00:00+00:00", "2026-12-21T13:15:00+00:00"


def test_hash_ignores_key_order():
    assert record_hash({"a": 1, "b": 2}) == record_hash({"b": 2, "a": 1})


def test_reloading_the_same_records_adds_nothing(db):
    records = [quarter_hour(A), quarter_hour(B)]
    assert load_raw(db, "realtime", records, run_id=1) == 2
    assert load_raw(db, "realtime", records, run_id=2) == 0


def test_a_correction_is_kept_next_to_the_old_value(db):
    load_raw(db, "realtime", [quarter_hour(A, consommation=None)], run_id=1)  # forecast only
    assert load_raw(db, "realtime", [quarter_hour(A, consommation=65000)], run_id=2) == 1

    rows = db.execute("SELECT run_id, payload->>'consommation' FROM raw_eco2mix ORDER BY id").fetchall()
    assert rows == [(1, None), (2, "65000")]


def test_records_are_stored_exactly_as_published(db):
    record = quarter_hour(A, hydraulique_fil_eau_eclusee="5462")  # the API sends this one as text
    load_raw(db, "realtime", [record], run_id=1)
    assert db.execute("SELECT payload FROM raw_eco2mix").fetchone()[0] == record


def test_datasets_are_kept_apart(db):
    load_raw(db, "realtime", [quarter_hour(A)], run_id=1)
    assert load_raw(db, "consolidated", [quarter_hour(A)], run_id=2) == 1


def test_a_record_without_timestamp_is_refused(db):
    with pytest.raises(ValueError):
        load_raw(db, "realtime", [{"consommation": 1}], run_id=1)
