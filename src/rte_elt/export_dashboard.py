"""Export the dbt marts to the Parquet files the Power BI report reads.

    python -m rte_elt.export_dashboard --out dashboard/data

Three files: one row per day (jours), one row per day and source (production) and a
calendar. The last day loaded is left out while RTE is still publishing it.
"""
import argparse
from datetime import date, timedelta
from pathlib import Path

import psycopg
import pyarrow as pa
import pyarrow.parquet as pq

from rte_elt.config import CONN_STR

# Order matters: the report stacks and colours the sources in this order.
SOURCES = [
    ("Nucléaire", "nuclear_gwh"),
    ("Éolien", "wind_gwh"),
    ("Hydraulique", "hydro_gwh"),
    ("Solaire", "solar_gwh"),
    ("Fossiles", "fossil_gwh"),
    ("Bioénergies", "bioenergy_gwh"),
]
MONTHS = ["janv.", "févr.", "mars", "avr.", "mai", "juin", "juil.", "août", "sept.", "oct.", "nov.", "déc."]
TOP_PEAKS = 10

DAYS_SQL = f"""
SELECT day, consumption_gwh, production_gwh, net_exchange_gwh, pumping_gwh, fossil_gwh,
       co2_g_per_kwh, peak_consumption_mw,
       to_char(peak_at AT TIME ZONE 'Europe/Paris', 'HH24:MI') AS peak_time,
       rank() OVER (ORDER BY peak_consumption_mw DESC) <= {TOP_PEAKS} AS top_peak,
       {", ".join(column for _, column in SOURCES)}
FROM dbt.fct_energy_daily
WHERE day < (SELECT max(day) FROM dbt.fct_energy_daily)
ORDER BY day
"""


def fetch_days(conn: psycopg.Connection) -> list[dict]:
    cur = conn.execute(DAYS_SQL)
    names = [c.name for c in cur.description]
    return [dict(zip(names, row)) for row in cur]


def num(value) -> float | None:
    return None if value is None else float(value)


def days_table(days: list[dict]) -> pa.Table:
    return pa.table({
        "date": pa.array([d["day"] for d in days], pa.date32()),
        "consommation_gwh": [num(d["consumption_gwh"]) for d in days],
        "production_gwh": [num(d["production_gwh"]) for d in days],
        # Negative when France exports more than it imports, as RTE publishes it.
        "echanges_gwh": [num(d["net_exchange_gwh"]) for d in days],
        "pompage_gwh": [num(d["pumping_gwh"]) for d in days],
        "fossile_gwh": [num(d["fossil_gwh"]) for d in days],
        "co2_g_kwh": [num(d["co2_g_per_kwh"]) for d in days],
        "pic_mw": pa.array([int(d["peak_consumption_mw"]) for d in days], pa.int64()),
        "heure_pic": [d["peak_time"] for d in days],
        "top10_pic": ["oui" if d["top_peak"] else "non" for d in days],
    })


def production_table(days: list[dict]) -> pa.Table:
    rows = [(d["day"], name, order, num(d[column]))
            for d in days for order, (name, column) in enumerate(SOURCES, start=1)]
    return pa.table({
        "date": pa.array([r[0] for r in rows], pa.date32()),
        "filiere": [r[1] for r in rows],
        "filiere_ordre": pa.array([r[2] for r in rows], pa.int64()),
        "gwh": [r[3] for r in rows],
    })


def calendar_table(first: date, last: date) -> pa.Table:
    dates = [first + timedelta(days=i) for i in range((last - first).days + 1)]
    return pa.table({
        "date": pa.array(dates, pa.date32()),
        "annee": pa.array([d.year for d in dates], pa.int64()),
        "mois_num": pa.array([d.month for d in dates], pa.int64()),
        "mois": [MONTHS[d.month - 1] for d in dates],
        "mois_cle": pa.array([d.year * 100 + d.month for d in dates], pa.int64()),
        "mois_annee": [f"{MONTHS[d.month - 1]} {d.year}" for d in dates],
        # First day of the month: lets charts use a continuous date axis that fits every month.
        "mois_debut": pa.array([d.replace(day=1) for d in dates], pa.date32()),
    })


def export(out: Path, conn_str: str = CONN_STR) -> dict[str, int]:
    with psycopg.connect(conn_str) as conn:
        days = fetch_days(conn)
    if not days:
        raise ValueError("dbt.fct_energy_daily has no complete day: run the loads and dbt first")
    tables = {
        "jours": days_table(days),
        "production": production_table(days),
        "calendrier": calendar_table(days[0]["day"], days[-1]["day"]),
    }
    out.mkdir(parents=True, exist_ok=True)
    for name, table in tables.items():
        pq.write_table(table, out / f"{name}.parquet")
    return {name: table.num_rows for name, table in tables.items()}


def main() -> None:
    parser = argparse.ArgumentParser(prog="export_dashboard")
    parser.add_argument("--out", type=Path, default=Path("dashboard/data"))
    for name, rows in export(parser.parse_args().out).items():
        print(f"{name}: {rows} rows")


if __name__ == "__main__":
    main()
