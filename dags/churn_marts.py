"""ETL: Iceberg (through Trino) -> curated marts in Postgres.

The lakehouse keeps the raw, versioned table; Superset should not have to
recompute churn rates on every panel load, and a dashboard that hits Spark files
directly cannot show history. So Airflow runs this on a schedule:

    extract    read the aggregates from Trino
    load       replace the mart tables in Postgres

Both tasks are idempotent (`CREATE TABLE IF NOT EXISTS` + `TRUNCATE`/insert), so
a retry cannot double-count rows.
"""

from __future__ import annotations

import datetime as dt
import os

import psycopg2
import trino
from airflow import DAG
from airflow.operators.python import PythonOperator

TRINO_HOST = os.environ.get("TRINO_HOST", "trino")
TRINO_PORT = int(os.environ.get("TRINO_PORT_INTERNAL", "8080"))
TRINO_CATALOG = os.environ.get("TRINO_CATALOG", "iceberg")
TRINO_SCHEMA = os.environ.get("TRINO_SCHEMA", "lakehouse")
SOURCE_TABLE = f"{TRINO_CATALOG}.{TRINO_SCHEMA}.churn_features"

PG_DSN = os.environ.get(
    "MARTS_DSN",
    "dbname=analytics user=lakehouse password=lakehouse host=postgres port=5432",
)

# One query per mart, all against the same table. Churn rate is the mean of the
# 0/1 `churned` column, which is why the column is loaded as an integer.
MARTS: dict[str, str] = {
    "mart_churn_by_contract": f"""
        SELECT contract AS dimension_value,
               COUNT(*) AS customers,
               AVG(churned) AS churn_rate,
               AVG(monthly_charge) AS avg_monthly_charge
        FROM {SOURCE_TABLE}
        GROUP BY contract
    """,
    "mart_churn_by_tenure_group": f"""
        SELECT CASE
                 WHEN tenure_months < 12 THEN '0-11 months'
                 WHEN tenure_months < 24 THEN '12-23 months'
                 WHEN tenure_months < 48 THEN '24-47 months'
                 ELSE '48+ months'
               END AS dimension_value,
               COUNT(*) AS customers,
               AVG(churned) AS churn_rate,
               AVG(monthly_charge) AS avg_monthly_charge
        FROM {SOURCE_TABLE}
        GROUP BY 1
    """,
    "mart_churn_by_internet_service": f"""
        SELECT internet_service AS dimension_value,
               COUNT(*) AS customers,
               AVG(churned) AS churn_rate,
               AVG(monthly_charge) AS avg_monthly_charge
        FROM {SOURCE_TABLE}
        GROUP BY internet_service
    """,
}

DDL = """
CREATE TABLE IF NOT EXISTS {table} (
    dimension_value     TEXT PRIMARY KEY,
    customers           INTEGER NOT NULL,
    churn_rate          NUMERIC(6,4) NOT NULL,
    avg_monthly_charge  NUMERIC(10,2) NOT NULL,
    loaded_at           TIMESTAMPTZ NOT NULL DEFAULT now()
)
"""


def extract(**context) -> dict:
    """Run every mart query on Trino and hand the rows to the next task."""
    connection = trino.dbapi.connect(
        host=TRINO_HOST,
        port=TRINO_PORT,
        user="airflow",
        catalog=TRINO_CATALOG,
        schema=TRINO_SCHEMA,
        http_scheme="http",
    )
    payload: dict[str, list[tuple]] = {}
    total = 0
    for table, sql in MARTS.items():
        cursor = connection.cursor()
        cursor.execute(sql)
        rows = cursor.fetchall()
        cursor.close()
        if not rows:
            raise ValueError(f"{table}: Trino returned no rows")
        payload[table] = rows
        total += len(rows)
    print(f"extracted {total} aggregate rows from {SOURCE_TABLE}")
    return payload


def load(ti=None, **context) -> None:
    """Replace each mart with the rows the extract task produced."""
    payload = ti.xcom_pull(task_ids="extract")
    with psycopg2.connect(PG_DSN) as connection:
        with connection.cursor() as cursor:
            for table, rows in payload.items():
                cursor.execute(DDL.format(table=table))
                cursor.execute(f"TRUNCATE {table}")
                cursor.executemany(
                    f"""
                    INSERT INTO {table}
                        (dimension_value, customers, churn_rate, avg_monthly_charge)
                    VALUES (%s, %s, %s, %s)
                    """,
                    rows,
                )
                print(f"loaded {len(rows)} rows into {table}")


with DAG(
    dag_id="churn_marts",
    description="Iceberg -> Trino -> curated churn marts in Postgres",
    start_date=dt.datetime(2026, 1, 1),
    schedule="@hourly",
    catchup=False,
    max_active_runs=1,
    default_args={"retries": 2, "retry_delay": dt.timedelta(seconds=30)},
    tags=["lakehouse", "etl"],
) as dag:
    extract_task = PythonOperator(task_id="extract", python_callable=extract)
    load_task = PythonOperator(task_id="load", python_callable=load)

    extract_task >> load_task
