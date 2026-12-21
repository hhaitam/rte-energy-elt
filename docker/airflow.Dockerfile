FROM apache/airflow:3.4.1-python3.12

# The loader needs psycopg 3 and requests, which this image already has.
# dbt gets its own environment: its dependencies clash with Airflow's.
USER root
RUN python -m venv /opt/dbt \
    && /opt/dbt/bin/pip install --no-cache-dir "dbt-core>=1.12,<2" "dbt-postgres>=1.11,<2"
USER airflow
