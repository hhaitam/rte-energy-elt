"""dbt builds the marts from what the loader stored, and stops on unbalanced data."""
import os
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path

import pytest
from psycopg.conninfo import conninfo_to_dict

from rte_elt.load import load_raw

pytest.importorskip("dbt", reason="needs the dbt extra: pip install -e '.[dev,dbt]'")


def dbt_build(conn_str, target_dir):
    db = conninfo_to_dict(conn_str)
    env = os.environ | {
        "RTE_DB_HOST": db["host"], "RTE_DB_PORT": str(db["port"]), "RTE_DB_NAME": db["dbname"],
        "RTE_DB_USER": db["user"], "RTE_DB_PASSWORD": db["password"],
    }
    return subprocess.run(
        [str(Path(sys.executable).parent / "dbt"), "--no-use-colors", "build",
         "--profiles-dir", ".", "--target-path", str(target_dir), "--log-path", str(target_dir)],
        cwd="dbt", env=env, capture_output=True, text=True,
    )


def one_day(exchange_mw=-10000, start=datetime(2025, 6, 9, 22, tzinfo=timezone.utc)):
    """Every quarter hour of one Paris day (10 June 2025 by default), balanced when exchanges are -10 GW."""
    return [
        {"date_heure": (start + timedelta(minutes=15 * i)).isoformat(), "consommation": 50000,
         "nucleaire": 45000, "eolien": 5000, "solaire": 5000, "hydraulique": 4000, "bioenergies": 1000,
         "gaz": 0, "charbon": 0, "fioul": 0, "pompage": 0, "ech_physiques": exchange_mw, "taux_co2": 10}
        for i in range(96)
    ]


def test_marts_are_built_from_the_raw_data(db, test_db, tmp_path):
    load_raw(db, "realtime", one_day(), run_id=1)
    result = dbt_build(test_db, tmp_path)
    assert result.returncode == 0, result.stdout

    day = db.execute(
        "SELECT day::text, is_complete, consumption_gwh, nuclear_gwh, net_exchange_gwh FROM dbt.fct_energy_daily"
    ).fetchall()
    assert day == [("2025-06-10", True, 1200, 1080, -240)]
    assert db.execute("SELECT consumption_twh FROM dbt.fct_energy_monthly").fetchone()[0] == Decimal("1.2")

    # The dashboard export reads the same tables. The last day is left out while RTE
    # may still be publishing it, so add a second day.
    pq = pytest.importorskip("pyarrow.parquet", reason="needs the export extra")
    from rte_elt.export_dashboard import export

    load_raw(db, "realtime", one_day(start=datetime(2025, 6, 10, 22, tzinfo=timezone.utc)), run_id=2)
    assert dbt_build(test_db, tmp_path / "second").returncode == 0
    rows = export(tmp_path / "data", test_db)

    assert rows == {"jours": 1, "production": 6, "calendrier": 1}
    production = pq.read_table(tmp_path / "data" / "production.parquet").to_pylist()
    assert [(p["filiere"], p["gwh"]) for p in production][:2] == [("Nucléaire", 1080.0), ("Éolien", 120.0)]
    assert sum(p["gwh"] for p in production) == 1440
    jour = pq.read_table(tmp_path / "data" / "jours.parquet").to_pylist()[0]
    assert (jour["consommation_gwh"], jour["echanges_gwh"], jour["top10_pic"]) == (1200, -240, "oui")


def test_unbalanced_data_stops_dbt_before_the_monthly_table(db, test_db, tmp_path):
    db.execute("DROP SCHEMA IF EXISTS dbt CASCADE")
    load_raw(db, "realtime", one_day(exchange_mw=0), run_id=1)  # 10 GW missing all day
    result = dbt_build(test_db, tmp_path)

    assert result.returncode == 1, result.stdout
    assert "energy_balance" in result.stdout
    assert db.execute("SELECT to_regclass('dbt.fct_energy_monthly')").fetchone()[0] is None
