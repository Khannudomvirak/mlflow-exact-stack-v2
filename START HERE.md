# Lakehouse + MLflow Quick Start

Keep the whole folder together; every path is relative.

- `Start Demo.bat` starts the full stack and opens the UIs.
- `Reset Demo.bat` wipes all Docker volumes and asks for confirmation.

## Before you start

- Docker Desktop is installed with the WSL2 backend. Start it and wait for the engine.
- Allow about 10 GB free disk for the first image pull, plus space for Tableau Desktop.
- Ports `5000`, `8200`, `8888`, `9000`, `9001`, `19120`, `9047`, `31010`, and `32010` must be free.

## 1. Reset only if reusing old data

On a fresh machine, skip this step. If Docker already has old volumes, either:

- double-click `Reset Demo.bat` and type `Y`, or
- open PowerShell in this folder and run:

```powershell
docker compose --profile dremio down -v
```

This wipes the old MinIO data, Nessie catalog, MLflow database, and Dremio data. It also removes Dremio's `admin123` user and the Nessie source, but the next `Start Demo.bat` recreates both from `.env` with the same password, so no manual setup is needed.

## 2. Start the full stack

Double-click `Start Demo.bat`.

It starts Vault, MinIO, Nessie, MLflow, Spark/Jupyter, and Dremio, loads the two Iceberg versions if the lakehouse is empty, and opens the UIs. The first run pulls images and can take several minutes.

## 3. MinIO login

- URL: <http://localhost:9001>
- Username: `minioadmin`
- Password: `minioadmin`

Buckets: `warehouse` for Iceberg data and `mlflow` for MLflow artifacts. These are local demo credentials only.

You never put this password anywhere: a one-shot `vault-init` step stores it in Vault (`secret/lakehouse/minio`), then gives Nessie, MLflow and Dremio one Vault identity each. A small sidecar logs in as that service and renders only its own keys, and each service also gets its own MinIO user locked to a single bucket (`nessie-svc` and `dremio-svc` on `warehouse`, `mlflow-svc` on `mlflow`, and Dremio's is read-only). Nothing to set up - see `README.md` for the commands that show it.

## 4. MLflow: create the two runs

On a fresh machine or after a reset, MLflow is empty. This is expected.

Open <http://localhost:8888/lab/tree/notebooks/lakehouse_mlflow.ipynb> and click **Run All** once.

That creates `rf-100` and `rf-300` and makes v1 the `champion` alias.

- MLflow: <http://localhost:5000>
- Experiment: `churn-lakehouse-exact-stack`

If you click **Run All** again, it adds versions and moves the champion.

## 5. Dremio (the BI box)

Open <http://localhost:9047> and log in as **`admin123`** / **`admin123`**. That is the password Tableau asks for later. It is not the MinIO login.

User and password are the same word: `admin123` clears Dremio's 8-character, one-digit minimum, where plain `admin` does not. Set `DREMIO_PASSWORD` in `.env` if you want a different one.

`Start Demo.bat` also creates the `nessie` source through the Dremio REST API, so there is no first-user screen and no source form to fill in. Running it a second time changes nothing.

It then opens Dremio and MinIO in a separate Chrome/Edge demo profile and signs in for both. If you see either login form instead, Dremio is `admin123` / `admin123` and MinIO is `minioadmin` / `minioadmin`; autologin falls back cleanly. Tableau still asks for the Dremio password once.

Manual fallback, only if the console says `Provisioning skipped` or an existing `admin123` uses a different password:

1. Create the admin user with username `admin123`; choose your own password. This is not the MinIO password. Keep the username `admin123` - the Tableau workbook stores it.
2. Add the catalog: **Sources -> + -> Nessie**
   - Name: `nessie`
   - Endpoint: `http://nessie:19120/api/v2`
   - Nessie authentication: **none**
   - Storage: **AWS**
   - AWS root path: `warehouse` (the field already shows `s3://`; do **not** add a leading slash, or it becomes `s3:///warehouse`)
   - Authentication method: **AWS Access Key**
   - AWS access key / secret: Dremio's own pair, not the MinIO root one. Print it with `docker compose run --rm --no-deps --entrypoint sh dremio-creds -c 'cat /credentials/s3.env'` (`S3_ACCESS_KEY` / `S3_SECRET_KEY`, user `dremio-svc`).
   - Other: add `fs.s3a.path.style.access=true`, `fs.s3a.endpoint=minio:9000`, `dremio.s3.compat=true`; uncheck **Encrypt connection**.
3. Run:

```sql
SELECT * FROM nessie.lakehouse.churn_features LIMIT 20;
```

This shows Dremio's table/query view.

## 6. Tableau churn dashboard

Install Tableau Desktop (the free edition is enough), then copy:

```text
Tableau Driver\dremio-jdbc-driver-26.0.5.jar
```

to:

```text
C:\Users\<you>\Documents\My Tableau Repository\Drivers
```

Restart Tableau. Open `Tableau_Churn_Dashboard.twb` in this folder and enter `admin123`. The **Churn Dashboard** tab shows churn by contract, tenure group, and internet service. Proof image: `assets\Tableau_Churn_Dashboard.png`.

## 7. Other UIs

- Deck: open it yourself (`MLflow_Exact_Stack_V2_Presentation.pptx`), then press `Alt+F5` in PowerPoint for Presenter View.
- JupyterLab: <http://localhost:8888>
- MLflow: <http://localhost:5000>
- MinIO: <http://localhost:9001>
- Nessie: <http://localhost:19120/api/v2/trees/main>
- Vault: <http://localhost:8200> (token `lakehouse-dev-root`)
- Dremio: <http://localhost:9047>

## 8. Modern stack: Trino + Superset + Airflow + Streamlit

This is the profile for the professor's latest request. It replaces Dremio and
Tableau with open-source tools on the same Iceberg table.

Double-click **`Modern Demo.bat`**. It starts Docker, brings up
`docker compose --profile modern`, waits for the four new UIs, seeds Superset and
opens the tabs.

- Superset <http://localhost:8088> - `admin` / `admin` - **Churn Dashboard (Trino)**
- Airflow <http://localhost:8085> - `admin` / `admin` - DAG `churn_marts`
- Streamlit <http://localhost:8501> - churn by contract / internet / tenure
- Trino <http://localhost:8080> - no UI; query it with the CLI

The DAG runs hourly and can be run once by hand:

```bash
docker compose --profile modern exec airflow airflow dags test churn_marts
docker compose --profile modern exec trino trino --catalog iceberg --schema lakehouse \
  --execute 'SELECT * FROM mart_churn_by_contract'
```

Run one profile at a time on this laptop. The modern profile does **not** start
Dremio; the dremio profile does **not** start Trino or Superset.

## If Dremio + notebook feel slow

Docker's WSL memory limit may be tight. Do not raise it above what your PC can spare; see the hardware notes in `README.md` for the tested settings. After changing `C:\Users\<you>\.wslconfig`, run:

```powershell
wsl --shutdown
```

Then restart Docker Desktop and run `Start Demo.bat` again.

## Stop / clean

Stop and keep data:

```powershell
docker compose --profile dremio down
```

Wipe everything:

- double-click `Reset Demo.bat`, or
- run `docker compose --profile dremio down -v`.

The reset also removes the Dremio user and the Nessie source, but `.env` survives, so the next `Start Demo.bat` recreates both with the same password - nothing to set up again. The Tableau workbook and its driver stay in this folder; reopen the workbook and enter that password.
