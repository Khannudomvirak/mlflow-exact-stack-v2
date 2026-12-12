# Lakehouse Demo: MinIO + Iceberg + Nessie + Spark + Trino + Superset + Airflow + Streamlit + MLflow

This is the stack follow-up demo: it keeps the architecture from the
professor's drawing and uses the **actual components**:

```
Sources (CSV batches)
      |
      v
Spark ingestion job
      |
      v
MinIO (S3)  ──  Parquet data files
      |          Iceberg table metadata
      |          Nessie catalog (warehouse = s3://warehouse/)
      |
      +──────────────> Spark (local[2]) ──> JupyterLab ──> MLflow
      |
      +──────────────> Trino ──> Superset dashboard
                          |
                          +──-> Streamlit, and Airflow marts in Postgres
```

The data path is real: the table is stored in object storage, cataloged by
Nessie, and read by Spark. MLflow is the added layer that records which exact
data version each model learned from.

## Preview

Real screenshots of the running stack, taken from the browser on 2026-12-10.

| Superset: churn dashboard over Trino | Streamlit: ad-hoc questions on the same table |
|---|---|
| ![Superset dashboard](assets/superset-dashboard.png) | ![Streamlit explorer](assets/streamlit.png) |

| Airflow: the hourly `churn_marts` DAG | MLflow: the two training runs |
|---|---|
| ![Airflow DAG](assets/airflow-dag.png) | ![MLflow runs](assets/mlflow.png) |

## The modern profile

The open-source quartet the professor asked for, on the same data and the same
catalog:

| Tool | Seat | Port |
|---|---|---|
| **Trino** | SQL over Iceberg through Nessie | 8080 |
| **Superset** | dashboards in a browser | 8088 |
| **Airflow** | scheduled ETL: Iceberg → Trino → curated marts in Postgres | 8085 |
| **Streamlit** | ad-hoc questions against the same Trino tables | 8501 |

```
CSV -> Spark -> Iceberg (MinIO) -> Nessie catalog
                                      |
                         +------------+------------+
                         v                         v
                  Trino (read-only)         MLflow (model + data version)
                    |        |
             Superset     Streamlit
                    ^
             Airflow hourly ETL -> Postgres marts -> Superset
```

Windows: double-click **`Modern Demo.bat`** (starts Docker, brings the stack up,
waits for the four UIs, seeds Superset, opens the tabs). Manual equivalent:

```bash
docker compose --profile modern up -d --build
docker compose --profile modern exec trino trino \
  --catalog iceberg --schema lakehouse --execute 'SELECT count(*) FROM churn_features'
docker compose --profile modern exec airflow airflow dags test churn_marts
```

Logins: Superset `admin`/`admin`, Airflow `admin`/`admin`, Trino has no auth and
is reachable only on localhost. On this 8 GB laptop the modern profile is the
one to run; the ML path (Spark, Jupyter, MLflow) runs alongside it.

Why Postgres exists: Airflow should not recompute churn rates on every panel
load, and Superset needs a metadata store. One container, two databases
(`analytics` for the marts, `superset` for its own metadata).

## What is running

| Diagram box | In this folder | Version |
|---|---|---|
| Sources | `data/churn_batch_1.csv`, `data/churn_batch_2.csv` | 2,000 + 500 rows |
| Data ingestion | `jobs/ingest.py` (Spark) | Spark 3.5.9 |
| Secrets | **Vault** dev server: one AppRole + KV path + MinIO user per service | 2.2.2 |
| S3 data lake | **MinIO**, bucket `warehouse` | `RELEASE.2026-10-23` |
| Iceberg tables | Apache Iceberg, Parquet data files | 1.11.0 |
| Catalog | **Nessie** REST catalog, RocksDB persistence | 0.109.0 |
| Compute engine (ML path) | Spark `local[2]` | 3.5.9 |
| Notebooks | JupyterLab | 4.4+ |
| Model lifecycle | **MLflow** tracking server + registry, artifacts in S3 | 3.17.2 |
| Compute engine (BI path) | **Trino**, read-only on Iceberg through Nessie | 479 |
| Dashboards | **Superset** in the browser, 4 charts | 4.1.2 |
| Scheduled ETL | **Airflow**, hourly Iceberg to Postgres marts | 3.x |
| Ad-hoc UI | **Streamlit** over the same Trino tables | 8501 |

### Vault: each service logs in as itself

Vault 2.2.2 runs in **dev mode**: in-memory store, already unsealed, fixed root
token `lakehouse-dev-root`. Only the one-shot `vault-init` container holds that
token. For each consumer it generates an S3 key pair at that service's own path
(`secret/lakehouse/s3/nessie`, `secret/lakehouse/s3/mlflow`, `secret/lakehouse/s3/trino`), writes a policy that
can read only that path, and creates an AppRole with a one-hour token TTL plus
that role's `role_id` / `secret_id` in the service's own volume.

Each consumer runs a small `*-creds` sidecar, which is the Vault image again. It
logs in through that AppRole, reads only its own secret, and renders
`S3_ACCESS_KEY` / `S3_SECRET_KEY` into a volume that only its own service mounts.
No two services share a credential, and no service ever sees the root token.

The storage side matches. `minio-provision` (the pinned MinIO image, which ships
`mc`) registers that same key pair as a MinIO user restricted to one bucket:
`nessie-svc` and `mlflow-svc` read and write their own bucket, and `trino-svc`
is **read-only** on `warehouse` - Trino only ever reads those tables, Spark is
what commits them. Each user gets a canned policy for exactly that.

```bash
docker compose logs vault-init minio-provision nessie-creds mlflow-creds trino-creds
docker compose exec vault sh -c 'VAULT_ADDR=http://127.0.0.1:8200 VAULT_TOKEN=lakehouse-dev-root vault kv get secret/lakehouse/s3/mlflow'
docker compose exec vault sh -c 'VAULT_ADDR=http://127.0.0.1:8200 VAULT_TOKEN=lakehouse-dev-root vault policy read lakehouse-s3-nessie'
```

To see the least privilege, log in as one service and try to read another
service's key or write its own:

```bash
docker compose run --rm --no-deps --entrypoint sh nessie-creds -c '
  export VAULT_ADDR=http://vault:8200
  export VAULT_TOKEN=$(vault write -field=token auth/approle/login \
    role_id="$(cat /approle/role_id)" secret_id="$(cat /approle/secret_id)")
  vault read -field=policies auth/token/lookup-self            # [default lakehouse-s3-nessie]
  vault kv get -field=access_key secret/lakehouse/s3/nessie    # allowed
  vault kv get -field=access_key secret/lakehouse/s3/mlflow    # 403
  vault kv put secret/lakehouse/s3/nessie access_key=x secret_key=y'  # 403
```

The same split holds at the bucket level: MLflow's key cannot list `warehouse`
and Nessie's cannot list `mlflow`; both answer `AccessDenied`.

That is identification and permission. The second half of service-to-service
authentication is that a credential is **temporary**: a service asks for one,
gets it with an expiry, and it dies on its own. `setup/temp_creds_demo.sh` shows
that on the live stack:

```bash
docker compose run --rm --no-deps --entrypoint sh minio-provision /temp-creds-demo.sh
```

It takes the `nessie` identity, issues a credential that expires in 20 minutes
(`TTL="30 minutes"` to change it, but MinIO refuses anything under 15), lists
`warehouse` with it, is refused on `mlflow`, and then revokes it. The root
account is used only to issue and revoke.

The sidecars also print the lease on their login (`token lease 3600s,
renewable`), so the identity itself is visibly temporary, not a stored password.

Vault UI: <http://localhost:8200>, token `lakehouse-dev-root` (set
`VAULT_DEV_ROOT_TOKEN_ID` in `.env` to change it; `VAULT_PORT` moves the port).

Two limits are deliberate. MinIO's own root login has to exist before anything
can store it, so that pair still arrives from `.env`; it is kept at
`secret/lakehouse/minio` for humans only, readable only by the root token - no
container uses it any more. And dev mode keeps secrets in memory, so they are
lost on restart and re-seeded on the next start. Rotating a live service's S3 key
is a manual sequence: remove `secret/lakehouse/s3/<service>` and that service's
file in the `s3seed` volume, run `docker compose up -d`, then recreate the
consumers (`docker compose up -d --force-recreate nessie mlflow`). Nothing
auto-rotates.

### The BI branch

Trino reads the same `iceberg.lakehouse.churn_features` table through Nessie and
serves it to Superset on 8088, to Streamlit on 8501, and to Airflow, which writes
the hourly marts into Postgres. Nothing in the BI path can write to the lake:
Trino's MinIO user is read-only, and Spark is the only writer.

Check it from the shell:

```bash
docker compose --profile modern exec trino trino   --catalog iceberg --schema lakehouse --execute 'SELECT count(*) FROM churn_features'
docker compose --profile modern exec trino trino   --execute 'SELECT * FROM postgresql.public.mart_churn_by_contract'
```

The second query is the federated one: Postgres marts and Iceberg tables in the
same statement, which is the point of putting Trino in front.

### Optional: the AI assistant panel (beta)

MLflow 3.17 ships an **Assistant** tab that can answer questions about the live
tracking data. Upstream it only answers clients on `127.0.0.1`, which a
Docker-published port can never be, so `Dockerfile.mlflow` runs
`setup/enable_mlflow_assistant.py` to lift that check and seed the provider.
Ollama is the backend because it needs no API key.

1. Install [Ollama](https://ollama.com) on the host and pull the model: `ollama pull qwen2.5-coder:3b`.
2. Start it so the container can reach it: `OLLAMA_HOST=0.0.0.0:11434 ollama serve`.
3. Rebuild once: `docker compose build mlflow && docker compose up -d mlflow`.
4. Open the **Assistant** tab inside an experiment page.

A different model: `MLFLOW_ASSISTANT_MODEL=qwen3.5:4b docker compose build mlflow`.

Caveats - this is a beta extra, not part of the demo path. The panel cannot save
its own settings (that route stays loopback-only), so the model is fixed at build
time. The Assistant's Bash tool runs inside the MLflow container, not on the
host. The patch is tied to MLflow 3.17.2 and fails the build loudly if a version
bump moves the code. Every evaluation run is plain MLflow; the assistant is only
for asking questions.

## Hardware reality (important)

- Host: **8.2 GB RAM** (7.6 GiB), 12 cores. The WSL VM is capped at **6 GB**
  (`memory=6GB`, `swap=4GB` in `~/.wslconfig`); the default ~3.9 GB was too
  small, and 7.4 GiB froze the host during a large image pull.
- Measured 2026-12-10 with the modern profile: MLflow 1.39 GB, Trino 0.76,
  Airflow 0.73, Nessie 0.18, MinIO 0.12, Streamlit 0.16, Superset 0.14,
  Postgres 0.04, Spark 0.10 - about **3.6 GB of containers**, host free RAM
  ~2.6 GB.
- The stack is tuned for this machine: MLflow runs with one worker, Spark uses a
  768 MB driver, Nessie a 512 MB heap and a 32 MB cache, Trino a 1 GB heap.
- The ML path (Spark, Jupyter, MLflow) stays up next to the modern profile. The
  MLflow container is the heaviest single box: stop it when you only need the
  BI path.

## Run it

### One click (recommended)

**Start here:** open **`START HERE.md`**; it has the logins and the click order.

Double-click **`Modern Demo.bat`**. It starts Docker Desktop if it is not
already running, brings the modern profile up, waits for Trino, Airflow,
Superset and Streamlit, runs the Spark ingest job if the lakehouse has no
Iceberg table yet, seeds the Superset dashboard, and opens the tabs:

- Superset: <http://localhost:8088> (`admin` / `admin`)
- Streamlit: <http://localhost:8501>
- Airflow: <http://localhost:8085> (`admin` / `admin`)
- MLflow: <http://localhost:5000>
- MinIO console: <http://localhost:9001> (`minioadmin` / `minioadmin`)
- Nessie API: <http://localhost:19120/api/v2/trees/main>
- Vault: <http://localhost:8200> (token `lakehouse-dev-root`; dev mode)

Keeping the existing lakehouse is deliberate: the saved outputs and MLflow runs
are shown as-is, and the script does not re-run the notebook. Slide 5 uses
`<training-hash>` / `<current-hash>` slots rather than fixed values, so a reset
does not invalidate it; the notebook and MLflow show the live hashes. If MLflow
has no runs yet (for example after a reset), click Run All once. Running it
again adds new runs and moves the `champion` alias; reset first for a clean
version-1 demo.

The first run downloads images and builds the Spark image (roughly 2 GB, several
minutes). Later runs are cached. `Reset Demo.bat` is the only utility, and
forced ingestion is a manual command below.

### Manual commands

```bash
# start everything
docker compose up -d --build

# create the two Iceberg versions (2,000 then 2,500 rows)
docker compose exec -T spark spark-submit --master "local[2]" /workspace/jobs/ingest.py

# optional: run the notebook headlessly (it already has outputs saved)
docker compose exec -T spark bash -lc \
  "cd /workspace && jupyter nbconvert --to notebook --execute --inplace notebooks/lakehouse_mlflow.ipynb"

# stop, keeping the data
docker compose down

# wipe all volumes
docker compose --profile modern down -v
```

`Modern Demo.bat` runs ingestion only when the `iceberg.lakehouse.churn_features`
table is missing, so an existing lakehouse is never loaded twice. To force a
rerun, use the `spark-submit` command above; to wipe all volumes, use the reset
command below.

## The 4-minute demo

1. **JupyterLab** — open `notebooks/lakehouse_mlflow.ipynb`. The saved outputs
   are already there; click **Run All** only if you want a live run. After a
   reset, Run All is required once and creates the two runs and v1.
   - Cell 3 shows the two Nessie commits and their row counts.
   - Cell 5 reads the same table at commit 1 (2,000 rows) and commit 2
     (2,500 rows): time travel on the exact data version.
   - Cell 7 trains `rf-100` and `rf-300`, logs metrics, the model and
     `training_nessie_commit` to MLflow.
   - Cell 9 sets the `champion` alias and loads it back through
     `models:/churn_classifier@champion`.
2. **MLflow** — experiment `churn-lakehouse-exact-stack`:
   - open either run → **Parameters** → `training_nessie_commit`
   - **Metrics** → compare `roc_auc` (≈0.799 vs ≈0.785)
   - **Artifacts** → `model/` and `plots/churn_by_contract.png`
   - **Models** → `churn_classifier` → versions 1/2 and the `champion` alias
3. **MinIO** — bucket `warehouse` → `lakehouse/churn_features_<uuid>/`:
   - `data/*.parquet` — the actual table data
   - `metadata/*.metadata.json` — Iceberg metadata (the current snapshot)
4. **Nessie** — `http://localhost:19120/api/v2/trees/main` shows the current
   commit hash. That hash is what MLflow logged.
5. **Trino** — `http://localhost:8080` is SQL over the same Iceberg table with
   no Spark session: `SELECT count(*) FROM iceberg.lakehouse.churn_features;`
   returns 2500. The federated query
   `SELECT * FROM postgresql.public.mart_churn_by_contract;` shows Postgres and
   Iceberg in one statement.
6. **Superset** — `http://localhost:8088` (`admin` / `admin`) → **Churn
   Dashboard (Trino)**: churn rate by contract, by tenure group and by internet
   service, all served by Trino from the same table.
7. **Airflow** — `http://localhost:8085` (`admin` / `admin`) → DAG
   `churn_marts`, hourly: reads Trino, writes the three Postgres marts Superset
   shows.

### The Nessie nuance (say this if asked)

Nessie deliberately returns **only the Iceberg snapshot that belongs to the
current Nessie commit**. It keeps the Git-like history itself, so time travel is
done with the Nessie commit hash:

```sql
SELECT * FROM nessie.lakehouse.`churn_features#<commit-hash>`;
```

That is why the MLflow parameter is `training_nessie_commit`, not an old
`training_snapshot_id`. The data version is still exact and reproducible; the
version handle is the catalog commit.

## Reset

Double-click **`Reset Demo.bat`**, or run:

```bash
docker compose --profile modern down -v
```

This removes the MinIO data, the Nessie RocksDB store, the MLflow database and
its S3 artifacts, the Postgres marts, the Airflow metadata and the seven Vault
volumes (`approle-nessie`, `approle-mlflow`, `approle-trino`, `s3-creds-nessie`,
`s3-creds-mlflow`, `s3-creds-trino`, `s3seed`); a stack created before these
volumes existed can also leave an unused `vault-creds` volume, which `down -v`
removes; Vault is in-memory and starts empty anyway. The notebook's saved
outputs stay in the file. `Modern Demo.bat` reloads the data; click Run All once
after the reset to recreate the two runs and v1. A reset creates new Nessie
commit hashes; slide 5 uses hash slots, so it stays valid - read the live values
from the notebook or MLflow (the row counts and metrics are deterministic).
Superset's dashboard is re-seeded by `superset-bootstrap` on the next start.

## Troubleshooting

- **`docker compose` cannot connect** - `Modern Demo.bat` starts Docker
  Desktop if it is installed. If it still fails, open Docker Desktop, wait for
  the engine, and run it again.
- **S3 access breaks after restarting Vault** — Vault keeps its store in memory, so
  `docker compose restart vault` empties it. `vault-init` restores the same keys from
  the `s3seed` volume on the next `up`, and running services keep working meanwhile.
  If that volume was deleted the keys rotate, so recreate the consumers:
  `docker compose up -d --force-recreate nessie mlflow`.
- **Airflow login says `The CSRF session token is missing`** - the webserver needs a
  fixed `AIRFLOW__WEBSERVER__SECRET_KEY` (the compose file sets
  `AIRFLOW_SECRET_KEY` or a dev default). If you hit it, reload the login page
  once so the browser replaces its stale session cookie, then sign in again.
- **Port already in use** - change `MLFLOW_PORT`, `JUPYTER_PORT`, `MINIO_API_PORT`,
  `MINIO_CONSOLE_PORT`, `NESSIE_PORT`, `VAULT_PORT`, `SUPERSET_PORT`,
  `AIRFLOW_PORT`, `STREAMLIT_PORT`, `TRINO_PORT` or `PG_PORT` in a `.env` file
  next to `docker-compose.yml`.
- **Notebook says `state/ingest_summary.json` is missing** - run the manual
  `spark-submit` command above. `Modern Demo.bat` loads the data
  automatically when it is missing.
- **MLflow returns `Invalid Host header`** — the compose file already allows
  the `mlflow:5000` host used inside the Docker network. If you change the
  service name, update `--allowed-hosts`.
- **Spark job is slow on the first run** — the JVM and Iceberg jars are warming
  up; subsequent runs are faster.
- **Docker Desktop struggles** - close other memory-heavy apps, or stop the
  MLflow container: it is the single heaviest one (about 1.4 GB).
- **Superset shows the dashboard but no data** - the Trino connection needs the
  Trino container healthy; check `docker compose ps` and re-run
  `docker compose exec superset /app/docker-bootstrap.sh` (or start
  `superset-bootstrap`) to re-seed.

## Files

```
MLflow Exact Stack V2/
├── docker-compose.yml          Vault, MinIO, Nessie, MLflow, Spark+Jupyter + modern profile
├── Dockerfile.spark            Spark 3.5.9 + Iceberg 1.11.0 + Jupyter + MLflow client
├── Dockerfile.mlflow           MLflow 3.17.2 + boto3 for S3 artifacts, plus the assistant patch
├── conf/spark-defaults.conf    Nessie REST catalog + memory settings
├── data/                       the two source batches (deterministic synthetic churn)
├── jobs/
│   ├── make_data.py            regenerate the source batches
│   └── ingest.py               Spark ingestion, two Nessie commits, time-travel check
├── notebooks/
│   └── lakehouse_mlflow.ipynb  training, MLflow logging, champion alias, chart
├── state/ingest_summary.json   commit hashes + row counts from the last ingestion
├── setup/vault_init.sh         seeds Vault KV, then one policy + AppRole per service
├── setup/vault_fetch.sh        per-service sidecar: AppRole login, renders only its keys
├── setup/minio_provision.sh    one bucket-scoped MinIO user per service, via mc
├── Dockerfile.superset         Superset 4.1.2
├── Dockerfile.airflow          Airflow with the Trino provider
├── Dockerfile.streamlit        Streamlit + Trino client
├── conf/trino/                 catalogs: iceberg (Nessie) + postgresql (federated)
├── conf/superset/              superset_config.py
├── setup/superset_bootstrap.py idempotent databases, datasets, 4 charts, dashboard
├── setup/postgres_init.sql     analytics + superset databases
├── apps/streamlit/app.py       ad-hoc Trino queries in a browser
├── dags/churn_marts.py         hourly Trino -> Postgres marts
├── assets/                     logos
├── Modern Demo.bat             the launcher: modern profile + all four UIs
├── Reset Demo.bat              wipe all Docker volumes
├── START HERE.md               the one-page guide for everyone
├── Presentation_Script.md      readable speaker notes / talk track
├── Lakehouse_Explainer.png     one-image visual explainer
├── MLflow_Exact_Stack_V2_Presentation.pptx   the 9-slide V2 deck
├── STS&Vault.pptx              the 9-slide service-to-service follow-up deck
├── STS&Vault_Script.md         its speaker script, 5:00
└── README.md
```

The V2 deck lives in this folder; its speaker notes are the full talk track
(no separate script). The Q&A slide is the prepared answer set.

## Screenshots

### Key Images

![Lakehouse Explainer](Lakehouse_Explainer.png)

