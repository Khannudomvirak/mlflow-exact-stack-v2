"""Streamlit front end for the lakehouse.

Query goes straight to Trino: this app is the "ask a question of the data"
tool, while Superset is the scheduled dashboard. Trino reads Iceberg through
Nessie, so the rows here are the same rows Spark ingested, at the current
catalog commit.
"""

from __future__ import annotations

import os

import altair as alt
import pandas as pd
import streamlit as st
import trino

TRINO_HOST = os.environ.get("TRINO_HOST", "trino")
TRINO_PORT = int(os.environ.get("TRINO_PORT_INTERNAL", "8080"))
TRINO_CATALOG = os.environ.get("TRINO_CATALOG", "iceberg")
TRINO_SCHEMA = os.environ.get("TRINO_SCHEMA", "lakehouse")


@st.cache_resource
def connection():
    return trino.dbapi.connect(
        host=TRINO_HOST,
        port=TRINO_PORT,
        user="streamlit",
        catalog=TRINO_CATALOG,
        schema=TRINO_SCHEMA,
        http_scheme="http",
    )


@st.cache_data(ttl=60)
def query(sql: str) -> pd.DataFrame:
    cursor = connection().cursor()
    cursor.execute(sql)
    rows = cursor.fetchall()
    columns = [column[0] for column in cursor.description]
    cursor.close()
    return pd.DataFrame(rows, columns=columns)


TABLE = f"{TRINO_CATALOG}.{TRINO_SCHEMA}.churn_features"

st.set_page_config(page_title="Lakehouse explorer", page_icon="🧊", layout="wide")
st.title("Lakehouse explorer")
st.caption(
    "Streamlit → Trino → Nessie → Iceberg → MinIO. The same table Spark wrote "
    "and MLflow trained on."
)

try:
    totals = query(
        f"SELECT count(*) AS customers, avg(churned) AS churn_rate, "
        f"avg(monthly_charge) AS avg_charge FROM {TABLE}"
    ).iloc[0]
except Exception as error:  # Trino is still starting, or Nessie is not up yet
    st.error(f"Trino did not answer yet: {error}")
    st.stop()

left, middle, right = st.columns(3)
left.metric("Customers", f"{int(totals['customers']):,}")
middle.metric("Churn rate", f"{totals['churn_rate']:.1%}")
right.metric("Average monthly charge", f"${totals['avg_charge']:.2f}")

dimension = st.selectbox(
    "Break churn down by",
    ["contract", "internet_service", "tenure_group"],
    format_func=lambda value: value.replace("_", " "),
)
tenure_group = """
  CASE
    WHEN tenure_months < 12 THEN '0-11 months'
    WHEN tenure_months < 24 THEN '12-23 months'
    WHEN tenure_months < 48 THEN '24-47 months'
    ELSE '48+ months'
  END
"""

by_dimension = query(
    f"""
    SELECT {tenure_group if dimension == 'tenure_group' else dimension} AS bucket,
           count(*) AS customers,
           avg(churned) AS churn_rate
    FROM {TABLE}
    GROUP BY 1
    ORDER BY churn_rate DESC
    """
)

chart = (
    alt.Chart(by_dimension)
    .mark_bar()
    .encode(
        x=alt.X("bucket:N", title=dimension.replace("_", " ")),
        y=alt.Y("churn_rate:Q", title="Churn rate", axis=alt.Axis(format="%")),
        tooltip=["bucket", "customers", alt.Tooltip("churn_rate:Q", format=".1%")],
    )
    .properties(height=320)
)
st.altair_chart(chart, use_container_width=True)

with st.expander("Rows behind the chart"):
    st.dataframe(by_dimension, use_container_width=True)

st.caption(
    "Read-only: Trino's MinIO identity is scoped to GetObject on the warehouse."
)
