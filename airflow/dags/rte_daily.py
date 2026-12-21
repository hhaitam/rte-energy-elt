"""Every morning: load what RTE published or corrected, rebuild the dbt models, then check
that the data is recent. A failure stops what depends on it, so the models are never
rebuilt from a half-finished load."""
from datetime import datetime, timedelta, timezone

import pendulum
from airflow.providers.standard.operators.bash import BashOperator
from airflow.sdk import dag, task


@dag(
    dag_id="rte_energy_daily",
    schedule="0 6 * * *",
    start_date=pendulum.datetime(2026, 12, 1, tz="Europe/Paris"),
    catchup=False,  # each run reloads a margin of past data, so missed days need no replay
    max_active_runs=1,
    default_args={"retries": 2, "retry_delay": timedelta(minutes=10)},
    tags=["rte"],
)
def rte_energy_daily():
    @task
    def load_realtime() -> dict:
        from rte_elt.ingest import ingest_incremental

        fetched, inserted = ingest_incremental("realtime")
        return {"fetched": fetched, "inserted": inserted}

    @task
    def load_consolidated() -> dict:
        from rte_elt.ingest import ingest_incremental

        fetched, inserted = ingest_incremental("consolidated")
        return {"fetched": fetched, "inserted": inserted}

    dbt_build = BashOperator(
        task_id="dbt_build",
        cwd="/opt/rte/dbt",
        # The code folder is read-only in the container: dbt writes its files to /tmp.
        bash_command="/opt/dbt/bin/dbt --no-use-colors build --profiles-dir . "
        "--target-path /tmp/dbt/target --log-path /tmp/dbt/logs",
        retries=0,  # a failed dbt test means bad data, which retrying will not fix
    )

    @task(retries=0)
    def check_freshness() -> str:
        import psycopg

        from rte_elt.checks import freshness_problem, latest_measured_point
        from rte_elt.config import CONN_STR

        with psycopg.connect(CONN_STR) as conn:
            latest = latest_measured_point(conn)
        problem = freshness_problem(latest, datetime.now(timezone.utc))
        if problem:
            raise ValueError(f"RTE data is stale: {problem}")
        return latest.isoformat()

    [load_realtime(), load_consolidated()] >> dbt_build >> check_freshness()


rte_energy_daily()
