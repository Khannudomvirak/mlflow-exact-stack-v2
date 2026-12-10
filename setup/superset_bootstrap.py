"""Seed Superset with the lakehouse connections, dataset, charts and dashboard.

Runs once after Superset answers `/health`, from the `superset-bootstrap`
service. Everything is idempotent: each object is looked up by name first, so a
second `docker compose up` adds nothing and never duplicates a chart.

The dataset is a virtual one: Superset stores the SQL and sends it to Trino,
which is the only place that knows how to read Iceberg through Nessie.
"""

from __future__ import annotations

import http.cookiejar
import json
import os
import time
import urllib.error
import urllib.request

BASE = os.environ.get("SUPERSET_URL", "http://superset:8088")
USER = os.environ.get("SUPERSET_ADMIN_USER", "admin")
PASSWORD = os.environ.get("SUPERSET_ADMIN_PASSWORD", "admin")

TRINO_URI = os.environ.get(
    "SUPERSET_TRINO_URI", "trino://trino@trino:8080/iceberg/lakehouse"
)
POSTGRES_URI = os.environ.get(
    "SUPERSET_POSTGRES_URI",
    "postgresql+psycopg2://lakehouse:lakehouse@postgres:5432/analytics",
)

DATASET_SQL = """
SELECT
  customer_id,
  contract,
  internet_service,
  churned,
  monthly_charge,
  support_calls,
  tenure_months,
  CASE
    WHEN tenure_months < 12 THEN '0-11 months'
    WHEN tenure_months < 24 THEN '12-23 months'
    WHEN tenure_months < 48 THEN '24-47 months'
    ELSE '48+ months'
  END AS tenure_group
FROM iceberg.lakehouse.churn_features
""".strip()

CHURN_RATE = {
    "expressionType": "SIMPLE",
    "column": {"column_name": "churned", "type": "INTEGER"},
    "aggregate": "AVG",
    "label": "Churn rate",
    "optionName": "metric_churn_rate",
}
CUSTOMERS = {
    "expressionType": "SIMPLE",
    "column": {"column_name": "customer_id", "type": "INTEGER"},
    "aggregate": "COUNT_DISTINCT",
    "label": "Customers",
    "optionName": "metric_customers",
}


# One cookie jar for the whole run: Superset's session cookie is what makes the
# CSRF token valid, and every write below needs both.
COOKIES = http.cookiejar.CookieJar()
OPENER = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(COOKIES))
CSRF_TOKEN = {"value": None}


def request(method, path, token=None, payload=None, expect=(200, 201)):
    url = f"{BASE}{path}"
    data = json.dumps(payload).encode() if payload is not None else None
    headers = {"Content-Type": "application/json", "Referer": BASE}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    if CSRF_TOKEN["value"] and method not in ("GET", "HEAD"):
        headers["X-CSRFToken"] = CSRF_TOKEN["value"]
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with OPENER.open(req, timeout=120) as response:
            body = response.read().decode()
            return response.status, (json.loads(body) if body else {})
    except urllib.error.HTTPError as error:
        body = error.read().decode()
        if error.code in expect:
            return error.code, (json.loads(body) if body.strip().startswith("{") else {})
        raise RuntimeError(f"{method} {path} -> {error.code}: {body[:400]}") from None


def wait_for_superset() -> None:
    for _ in range(120):
        try:
            with urllib.request.urlopen(f"{BASE}/health", timeout=5) as response:
                if response.status == 200:
                    return
        except Exception:
            pass
        time.sleep(3)
    raise SystemExit("Superset never answered /health")


def login() -> str:
    status, body = request(
        "POST",
        "/api/v1/security/login",
        payload={
            "username": USER,
            "password": PASSWORD,
            "provider": "db",
            "refresh": True,
        },
        expect=(200,),
    )
    return body["access_token"]


def fetch_csrf(token: str) -> None:
    status, body = request("GET", "/api/v1/security/csrf_token/", token=token, expect=(200,))
    CSRF_TOKEN["value"] = body["result"]


def ensure_database(token, name, uri):
    status, body = request("GET", "/api/v1/database/?q=(page_size:100)", token=token)
    for item in body.get("result", []):
        if item["database_name"] == name:
            return item["id"]
    status, body = request(
        "POST",
        "/api/v1/database/",
        token=token,
        payload={
            "database_name": name,
            "sqlalchemy_uri": uri,
            "expose_in_sqllab": True,
            "allow_run_async": False,
            "allow_ctas": False,
            "allow_cvas": False,
            "allow_dml": False,
        },
    )
    return body["id"]


def ensure_dataset(token, database_id, name, sql=DATASET_SQL, schema=""):
    status, body = request("GET", "/api/v1/dataset/?q=(page_size:100)", token=token)
    for item in body.get("result", []):
        if item["table_name"] == name:
            return item["id"]
    payload = {
        "database": database_id,
        "table_name": name,
        "schema": schema,
        "owners": [1],
    }
    if sql:
        payload["sql"] = sql
    status, body = request("POST", "/api/v1/dataset/", token=token, payload=payload)
    return body["id"]


def ensure_chart(token, name, dataset_id, params):
    body_params = json.dumps({**params, "datasource": f"{dataset_id}__table"})
    payload = {
        "slice_name": name,
        "viz_type": params["viz_type"],
        "datasource_id": dataset_id,
        "datasource_type": "table",
        "params": body_params,
    }
    status, body = request("GET", "/api/v1/chart/?q=(page_size:100)", token=token)
    for item in body.get("result", []):
        if item["slice_name"] == name:
            # Charts created by an earlier version of this script keep their old
            # viz_type and params; update in place instead of adding a twin.
            request("PUT", f"/api/v1/chart/{item['id']}", token=token, payload=payload)
            return item["id"]
    status, body = request("POST", "/api/v1/chart/", token=token, payload=payload)
    return body["id"]


MART_CHURN_RATE = {
    "expressionType": "SIMPLE",
    "column": {"column_name": "churn_rate", "type": "NUMERIC"},
    "aggregate": "AVG",
    "label": "Churn rate (mart)",
    "optionName": "metric_mart_churn_rate",
}


def bar_params(title, groupby, metric=CHURN_RATE):
    # viz_type "dist_bar" is the categorical bar chart. Plain "bar" in 4.1 is
    # the legacy *time-series* bar and fails at render time with "Datetime
    # column not provided as part table configuration"; "contract" is not a
    # date column.
    return {
        "viz_type": "dist_bar",
        "groupby": [groupby],
        "metrics": [metric],
        "adhoc_filters": [],
        "row_limit": 50,
        "order_desc": True,
        "time_range": "No filter",
        "y_axis_format": ".1%",
        "show_legend": False,
        "rich_tooltip": True,
        "color_scheme": "supersetColors",
    }


def ensure_dashboard(token, name, chart_ids):
    existing = None
    status, body = request("GET", "/api/v1/dashboard/?q=(page_size:100)", token=token)
    for item in body.get("result", []):
        if item["dashboard_title"] == name:
            existing = item["id"]

    position = {
        "DASHBOARD_VERSION_KEY": "v2",
        "ROOT_ID": {"type": "ROOT", "id": "ROOT_ID", "children": ["GRID_ID"]},
        "GRID_ID": {"type": "GRID", "id": "GRID_ID", "children": [], "parents": ["ROOT_ID"]},
        "HEADER_ID": {"type": "HEADER", "id": "HEADER_ID", "meta": {"text": name}},
    }
    # Two charts per row, so all four fit on one screen instead of a long scroll.
    for index, chart_id in enumerate(chart_ids, start=1):
        row_id = f"ROW-{(index - 1) // 2 + 1}"
        chart_key = f"CHART-{index}"
        if row_id not in position:
            position["GRID_ID"]["children"].append(row_id)
            position[row_id] = {
                "type": "ROW",
                "id": row_id,
                "children": [],
                "parents": ["ROOT_ID", "GRID_ID"],
                "meta": {"background": "BACKGROUND_TRANSPARENT"},
            }
        position[row_id]["children"].append(chart_key)
        position[chart_key] = {
            "type": "CHART",
            "id": chart_key,
            "children": [],
            "parents": ["ROOT_ID", "GRID_ID", row_id],
            "meta": {"chartId": chart_id, "width": 6, "height": 50},
        }

    payload = {
        "dashboard_title": name,
        "published": True,
        "position_json": json.dumps(position),
        # `positions` inside json_metadata is what attaches the charts: only the
        # PUT path calls DashboardDAO.set_dash_metadata, which rebuilds
        # dashboard.slices from the chartIds found there. Without it the layout
        # renders "There is no chart definition associated with this component".
        "json_metadata": json.dumps({"chart_configuration": {}, "positions": position}),
    }
    if existing:
        # Re-running after a chart was added must put it on the dashboard too.
        request("PUT", f"/api/v1/dashboard/{existing}", token=token, payload=payload)
        return existing
    status, body = request("POST", "/api/v1/dashboard/", token=token, payload=payload)
    dashboard_id = body["id"]
    # Creation does not attach charts; the update path does.
    request("PUT", f"/api/v1/dashboard/{dashboard_id}", token=token, payload=payload)
    return dashboard_id


def main() -> int:
    wait_for_superset()
    token = login()
    fetch_csrf(token)

    trino_id = ensure_database(token, "Lakehouse Trino", TRINO_URI)
    print(f"database: Lakehouse Trino -> id {trino_id}")
    postgres_id = ensure_database(token, "Marts Postgres", POSTGRES_URI)
    print(f"database: Marts Postgres -> id {postgres_id}")

    dataset_id = ensure_dataset(token, trino_id, "churn_overview")
    print(f"dataset: churn_overview -> id {dataset_id}")

    # The mart Airflow writes. A physical table, because the DAG already did the
    # aggregation; the dashboard is proof the ETL ran.
    mart_id = ensure_dataset(
        token, postgres_id, "mart_churn_by_contract", sql=None, schema="public"
    )
    print(f"dataset: mart_churn_by_contract -> id {mart_id}")

    charts = [
        ensure_chart(token, "Churn rate by contract", dataset_id, bar_params("Churn rate by contract", "contract")),
        ensure_chart(token, "Churn rate by tenure group", dataset_id, bar_params("Churn rate by tenure group", "tenure_group")),
        ensure_chart(token, "Churn rate by internet service", dataset_id, bar_params("Churn rate by internet service", "internet_service")),
        ensure_chart(
            token,
            "Churn by contract (marts, Airflow)",
            mart_id,
            bar_params("Churn by contract (marts, Airflow)", "dimension_value", MART_CHURN_RATE),
        ),
    ]
    print(f"charts: {charts}")

    dashboard_id = ensure_dashboard(token, "Churn Dashboard (Trino)", charts)
    print(f"dashboard: Churn Dashboard (Trino) -> id {dashboard_id}")
    print(f"open {BASE}/superset/dashboard/{dashboard_id}/")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
