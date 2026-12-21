"""The DAG loads without errors and runs its steps in the right order.
Runs inside the Airflow image (see CI); skipped where Airflow is not installed."""
from pathlib import Path

import pytest

pytest.importorskip("airflow")

from airflow.dag_processing.dagbag import DagBag  # noqa: E402


@pytest.fixture(scope="module")
def dag():
    bag = DagBag(dag_folder=Path("airflow/dags"))
    assert bag.import_errors == {}
    return bag.dags["rte_energy_daily"]  # parsed from the file, no Airflow database needed


def test_dag_runs_every_morning_without_replaying_missed_days(dag):
    assert dag.timetable.expression == "0 6 * * *"
    assert str(dag.timetable.timezone) == "Europe/Paris"
    assert dag.catchup is False
    assert dag.max_active_runs == 1


def test_models_are_rebuilt_only_after_both_loads(dag):
    assert dag.get_task("dbt_build").upstream_task_ids == {"load_realtime", "load_consolidated"}
    assert dag.get_task("check_freshness").upstream_task_ids == {"dbt_build"}


def test_loads_retry_but_data_checks_do_not(dag):
    assert dag.get_task("load_realtime").retries == 2
    assert dag.get_task("dbt_build").retries == 0
    assert dag.get_task("check_freshness").retries == 0
