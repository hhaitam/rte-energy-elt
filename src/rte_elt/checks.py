from datetime import datetime, timedelta

import psycopg

# RTE publishes real-time values with a delay of about an hour.
MAX_DATA_AGE = timedelta(hours=3)


def freshness_problem(latest: datetime | None, now: datetime, max_age: timedelta = MAX_DATA_AGE) -> str | None:
    """Why the data is too old to trust, or None if it is fresh enough."""
    if latest is None:
        return "no measured data at all"
    age = now - latest
    if age > max_age:
        return f"latest measured point is {latest.isoformat()}, {age} old (limit {max_age})"
    return None


def latest_measured_point(conn: psycopg.Connection) -> datetime | None:
    """Latest point in the cleaned staging model built by dbt."""
    return conn.execute("SELECT max(measured_at) FROM dbt.stg_eco2mix").fetchone()[0]
