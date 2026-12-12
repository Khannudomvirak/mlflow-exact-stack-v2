# Lakehouse Quick Start

Keep the whole folder together; every path is relative.

- `Modern Demo.bat` starts the stack and opens the four UIs.
- `Reset Demo.bat` wipes all Docker volumes and asks for confirmation.

## Before you start

- Docker Desktop is installed with the WSL2 backend. Start it and wait for the engine.
- Allow about 10 GB free disk for the first image pull.
- Ports `5000`, `8080`, `8085`, `8088`, `8200`, `8501`, `8888`, `9000`, `9001`, `19120`, and `5433` must be free.

## 1. Reset only if reusing old data

On a fresh machine, skip this step. If Docker already has old volumes, either:

- double-click `Reset Demo.bat` and type `Y`, or
- open PowerShell in this folder and run:

```powershell
docker compose --profile modern down -v
```

This wipes the MinIO data, the Nessie catalog, the MLflow database, the Postgres
marts, the Airflow metadata and all Vault state. The next `Modern Demo.bat`
rebuilds everything it can on its own: it runs the Spark ingest job whenever the
`iceberg.lakehouse.churn_features` table is missing, so a reset no longer leaves
the dashboards reading an empty lakehouse.

## 2. Start the stack

Double-click `Modern Demo.bat`.

It starts Docker Desktop if needed, brings up Vault, MinIO, Nessie, MLflow,
Spark/Jupyter, Trino, Postgres, Superset, Airflow and Streamlit, creates the
Iceberg table with the Spark ingest job when the lakehouse is empty (2,000 rows
and then 2,500), seeds the Superset dashboard, and opens the tabs. The first run
pulls images and can take several minutes.

## 3. Superset (dashboards)

- URL: <http://localhost:8088>
- Login: `admin` / `admin`
- Open **Churn Dashboard (Trino)**: four charts, one of them the churn rate by
  contract.

The dashboard reads Trino, which reads the Iceberg table through Nessie. Nothing
to configure: the bootstrap step creates the two database connections, the
datasets, the charts and the dashboard, and running it again changes nothing.

## 4. Airflow (scheduled ETL)

- URL: <http://localhost:8085>
- Login: `admin` / `admin`
- DAG: `churn_marts`, hourly

It pulls the three churn aggregates out of Trino with SQL and loads them into
Postgres (`analytics` database), where Superset can read them instead of
recomputing on every panel load. Run it once by hand:

```powershell
docker compose --profile modern exec airflow airflow dags test churn_marts
```

Expected tail: `extracted 10 aggregate rows`, then `3`, `4` and `3` rows loaded
into `mart_churn_by_contract`, `mart_churn_by_tenure_group` and
`mart_churn_by_internet_service`.

## 5. Streamlit and Trino

- Streamlit: <http://localhost:8501>. Pick a dimension, see churn rate live.
- Trino: <http://localhost:8080>. No UI; query it from the shell:

```powershell
docker compose --profile modern exec trino trino --catalog iceberg --schema lakehouse --execute 'SELECT count(*) FROM churn_features'
docker compose --profile modern exec trino trino --execute 'SELECT * FROM postgresql.public.mart_churn_by_contract'
```

The first returns `2500`, the second the federated query: Postgres and Iceberg in
one statement.

## 6. MinIO login

- URL: <http://localhost:9001>
- Username: `minioadmin`
- Password: `minioadmin`

Buckets: `warehouse` for Iceberg data and `mlflow` for MLflow artifacts. These are
local demo credentials only.

You never put this password anywhere else: a one-shot `vault-init` step stores it
in Vault (`secret/lakehouse/minio`), then gives Nessie, MLflow and Trino one Vault
identity each. A small sidecar logs in as that service and renders only its own
keys, and each service also gets its own MinIO user locked to a single bucket
(`nessie-svc` and `trino-svc` on `warehouse`, `mlflow-svc` on `mlflow`, and
Trino's is read-only). Nothing to set up - see `README.md` for the commands that
show it.

## 7. MLflow: create the two runs

On a fresh machine or after a reset, MLflow is empty. This is expected.

Open <http://localhost:8888/lab/tree/notebooks/lakehouse_mlflow.ipynb> and click
**Run All** once. That creates `rf-100` and `rf-300` and makes v1 the `champion`
alias.

- MLflow: <http://localhost:5000>
- Experiment: `churn-lakehouse-exact-stack`

If you click **Run All** again, it adds versions and moves the champion.

## 8. Other UIs

- Deck: open `MLflow_Exact_Stack_V2_Presentation.pptx`, then press `Alt+F5` in
  PowerPoint for Presenter View.
- JupyterLab: <http://localhost:8888>
- MLflow: <http://localhost:5000>
- MinIO: <http://localhost:9001>
- Nessie: <http://localhost:19120/api/v2/trees/main>
- Vault: <http://localhost:8200> (token `lakehouse-dev-root`)
- Postgres: `localhost:5433`, database `analytics`, user and password `lakehouse`

## If the stack feels slow

Docker's WSL memory limit may be tight. Do not raise it above what your PC can
spare; see the hardware notes in `README.md` for the tested settings. After
changing `C:\Users\<you>\.wslconfig`, run:

```powershell
wsl --shutdown
```

Then restart Docker Desktop and run `Modern Demo.bat` again. If you only need the
BI path, `docker stop lakehouse-exact-mlflow-1` frees about 1.4 GB.

## Stop / clean

Stop and keep data:

```powershell
docker compose --profile modern down
```

Wipe everything:

- double-click `Reset Demo.bat`, or
- run `docker compose --profile modern down -v`.

`.env` survives, so the next `Modern Demo.bat` needs no setup again.
