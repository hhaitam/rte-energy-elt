# RTE Energy ELT

An incremental ELT pipeline for French electricity data: consumption, production by
source and CO₂ intensity, every quarter hour, published by RTE (eco2mix).

Loading, dbt models, daily scheduling with Airflow and a Power BI dashboard are done.

![Power BI dashboard, overview page](dashboard/images/page-1.png)

```mermaid
flowchart LR
    API[RTE open data API] -->|Python, incremental| RAW[(raw_eco2mix<br/>every version)]
    RAW -->|dbt| STG[stg_eco2mix<br/>one clean row per point]
    STG --> DAY[fct_energy_daily]
    DAY --> MONTH[fct_energy_monthly]
    AF{{Airflow, every day at 06:00}} -.-> API
    DAY -.->|Parquet export| BI[Power BI dashboard]
```

## What it does

- **Two sources** from RTE's open data portal (ODRÉ), no API key needed:
  - *real time*: the last weeks, updated during the day, with forecasts for the hours ahead;
  - *consolidated*: every quarter hour since 2012, corrected the following year.
- **Incremental loading**: each run reloads a margin before the last measured value
  (3 days for real time, 400 days for consolidated), so RTE's corrections are picked up.
- **Raw layer that keeps history**: records are stored exactly as published. A record that
  comes back unchanged is not stored again; a corrected record is stored next to the old one.
- **Run log**: every run is recorded in `ingestion_runs` with its window, row counts and
  status. A failed run is recorded and loads nothing.

## Things the source data does

- Consolidated rows exist every 15 minutes, but only those at :00 and :30 hold values.
- Real-time rows for the coming hours hold forecasts but no measured consumption.
- Some columns arrive as text instead of numbers (`"5462"`), and one value is `"ND"`
  (not available).
- When clocks go forward in spring, RTE still publishes the missing local hour (02:00 to
  02:45). Those rows share their UTC time and values with the 03:00 to 03:45 rows: 16 such
  pairs between 2023 and 2026.

The raw layer keeps all of this as is; the dbt models deal with it.

## dbt models

- **`stg_eco2mix`** (view): one row per measured point, in MW. Keeps the best version of
  each point (consolidated beats real time, the latest correction wins), drops forecasts and
  empty placeholders, turns text into numbers and removes the clock-change duplicates.
- **`fct_energy_daily`**: one row per French local day, in GWh: consumption, production by
  source, exchanges, share of low-carbon production, CO₂ intensity and the daily peak.
  Energy is computed as average power × the real length of the day (23 or 25 hours when
  clocks change), so it stays right whether points are 15 or 30 minutes apart.
  `is_complete` flags days with missing points.
- **`fct_energy_monthly`**: the same per month, in TWh. Shares and CO₂ intensity are
  weighted by energy, not averaged day by day.

Checks run on every build:

- 7 unit tests on made-up rows, one per rule above;
- 17 data tests: unique days and points, values in a plausible range, and two custom tests:
  - **energy balance**: each day, production + exchanges + pumping must equal consumption
    within 1% (RTE's own figures agree within 0.3%), so lost or double-counted data fails;
  - **complete days**: a day may miss at most one hour of points.

A failed check stops the build before the next model, so bad data never reaches the
monthly table.

Totals from 2023 to 2025 (consolidated data):

| Year | Consumption | Production | Nuclear | Net exports | Low-carbon share |
|------|------------:|-----------:|--------:|------------:|-----------------:|
| 2023 | 435.6 TWh | 492.6 TWh | 320.2 TWh | 50.7 TWh | 93.7% |
| 2024 | 440.1 TWh | 537.7 TWh | 361.7 TWh | 89.6 TWh | 96.4% |
| 2025 | 443.9 TWh | 545.9 TWh | 373.0 TWh | 93.2 TWh | 96.7% |

## Scheduling (Airflow)

The DAG `rte_energy_daily` runs every day at 06:00, Paris time:

```mermaid
flowchart LR
    R[load_realtime] --> D[dbt_build]
    C[load_consolidated] --> D
    D --> F[check_freshness]
```

- The two loads run side by side and retry twice, 10 minutes apart, since the API can be
  briefly unavailable.
- `dbt_build` runs only once both loads have succeeded, so the models are never rebuilt from
  a half-finished load. It does not retry: a failed dbt test means bad data.
- `check_freshness` fails if the latest measured point is more than 3 hours old, which
  catches the case where RTE stops publishing while every run still "succeeds".
- Missed days are not replayed (`catchup=False`): each run already reloads a margin of
  past data.

Airflow 3.4 runs in one container (`airflow standalone`, LocalExecutor) and keeps its state
in an `airflow` database on the same Postgres server. dbt has its own Python environment in
the image, because its dependencies clash with Airflow's.

## Dashboard

A three-page Power BI report in [`dashboard/`](dashboard/README.md), saved as a Power BI
project so it lives in Git as text: the year at a glance, winter against summer, and three
findings (record exports, solar nearly doubling, three times more CO₂ per kWh in winter).
`python -m rte_elt.export_dashboard` writes the Parquet files it reads.

## How to run it

Prerequisites: Docker, Python 3.10+.

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev,dbt]"

docker compose -f docker/docker-compose.yml up -d
until docker exec rte_postgres psql -U rte_user -d rte -c "select 1" >/dev/null 2>&1; do sleep 1; done
for t in raw_eco2mix ingestion_runs; do
  docker exec -i rte_postgres psql -U rte_user -d rte < sql/$t.sql
done

python -m rte_elt.cli backfill --from-year 2023   # history, one call per year
python -m rte_elt.cli incremental                 # what is new or corrected

cd dbt && dbt build --profiles-dir .              # models and their checks
```

To schedule it, start Airflow too (the first start builds the image):

```bash
docker compose -f docker/docker-compose.yml --profile airflow up -d
docker exec rte_airflow airflow dags unpause rte_energy_daily
```

The Airflow UI is then at http://localhost:8080. It has no login screen and is meant for
local use only: the port is open to this machine alone.

## Tests

```bash
pytest -m "not integration"   # no database needed
pytest -m integration         # needs the Postgres container; uses a separate rte_test database
```

The integration tests also run dbt on a test database: once on balanced data, and once on
data with a missing source, where dbt must stop before the monthly table.

The DAG tests (`tests/test_dag.py`) need Airflow, so CI runs them inside the Airflow image:
the DAG must load without errors, run at 06:00 Paris time, and keep its steps in order.

CI runs all of them on every pull request.

Data: RTE eco2mix, via ODRÉ (opendata.reseaux-energies.fr), Licence Ouverte v2.0.
