import os
from pathlib import Path

import psycopg
import pytest
from psycopg.conninfo import conninfo_to_dict, make_conninfo

TEST_DB = "rte_test"
ADMIN_CONN_STR = os.environ.get(
    "RTE_CONN_STR", "host=localhost port=5433 dbname=rte user=rte_user password=rte_pass"
)
# Must be set before any rte_elt module is imported: tests never touch the real database.
os.environ["RTE_CONN_STR"] = make_conninfo(ADMIN_CONN_STR, dbname=TEST_DB)
assert conninfo_to_dict(os.environ["RTE_CONN_STR"])["dbname"] == TEST_DB


@pytest.fixture(scope="session")
def test_db() -> str:
    with psycopg.connect(ADMIN_CONN_STR, autocommit=True) as conn:
        conn.execute(f"DROP DATABASE IF EXISTS {TEST_DB} WITH (FORCE)")
        conn.execute(f"CREATE DATABASE {TEST_DB}")
    with psycopg.connect(os.environ["RTE_CONN_STR"]) as conn:
        for table in ("raw_eco2mix", "ingestion_runs"):
            conn.execute(Path(f"sql/{table}.sql").read_text())
    return os.environ["RTE_CONN_STR"]


@pytest.fixture
def db(test_db):
    """An empty warehouse for each test."""
    with psycopg.connect(test_db, autocommit=True) as conn:
        conn.execute("TRUNCATE raw_eco2mix, ingestion_runs RESTART IDENTITY")
        yield conn


def quarter_hour(stamp: str, consommation: int | None = 65000, **values) -> dict:
    """A record shaped like the API's answer."""
    return {"perimetre": "France", "date_heure": stamp, "consommation": consommation, "nucleaire": 48000, **values}


def pytest_collection_modifyitems(items):
    """A test that uses the database is an integration test."""
    for item in items:
        if "test_db" in getattr(item, "fixturenames", ()):
            item.add_marker(pytest.mark.integration)
