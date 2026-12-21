# RTE Energy ELT

An incremental ELT pipeline for French electricity data: consumption, production by
source and CO₂ intensity, every quarter hour, published by RTE (eco2mix).

Work in progress. This first step loads the raw data; models, scheduling and a dashboard
come next.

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
- One real-time column, `hydraulique_fil_eau_eclusee`, arrives as text instead of a number.
- When clocks go forward in spring, RTE still publishes the missing local hour (02:00 to
  02:45). Those rows share their UTC time and values with the 03:00 to 03:45 rows: 16 such
  pairs between 2023 and 2026.

The raw layer keeps all of this as is; cleaning belongs to the next layer.

## How to run it

Prerequisites: Docker, Python 3.10+.

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"

docker compose -f docker/docker-compose.yml up -d
until docker exec rte_postgres psql -U rte_user -d rte -c "select 1" >/dev/null 2>&1; do sleep 1; done
for t in raw_eco2mix ingestion_runs; do
  docker exec -i rte_postgres psql -U rte_user -d rte < sql/$t.sql
done

python -m rte_elt.cli backfill --from-year 2023   # history, one call per year
python -m rte_elt.cli incremental                 # what is new or corrected
```

## Tests

```bash
pytest -m "not integration"   # no database needed
pytest -m integration         # needs the Postgres container; uses a separate rte_test database
```

CI runs both on every pull request.

Data: RTE eco2mix, via ODRÉ (opendata.reseaux-energies.fr), Licence Ouverte v2.0.
