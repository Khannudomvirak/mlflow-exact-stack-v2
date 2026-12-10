# AGENTS.md — MLflow Exact Stack V2 (this repository only)

Rules here cover this repo. Other projects in the workspace (`../MLflow PIP Only V1/`, `../Paper Presentation/`, `PP/Project Practicum I/`) have their own files and their own rules; do not carry Docker/Vault instructions into them, or theirs into here.

Group 6 deliverable for paper **2310.08697** and the professor's question: *where does MLflow fit in a lakehouse, and how would you build it?* The product is a working Docker demo of the exact architecture, **not** a churn-prediction product: the churn data is the test load that proves one Iceberg table can serve a BI dashboard and train a model, with MLflow tying each model to the data version it learned from.

Everything is pinned and verified on one 8 GB Windows laptop. Claims in this file were checked against the files listed under "Verification"; anything untested is marked as such.

## Commands

```bash
# Windows, the supported path (Docker Desktop must be running)
"Start Demo.bat"                      # dremio profile: up + wait + provision + ingest if stale + UIs
"Modern Demo.bat"                     # modern profile: Trino + Superset + Airflow + Streamlit
"Show STS.bat"                        # temporary-credential demo on a LIVE stack
"Reset Demo.bat"                      # destructive: down -v, wipes all 11 volumes

# any OS
docker compose --profile dremio up -d --build
docker compose --profile modern up -d --build
docker compose exec -T spark spark-submit --master "local[2]" /workspace/jobs/ingest.py
docker compose --profile dremio down -v --remove-orphans
# one MLflow run/registry set (manual, never automatic):
# Jupyter -> notebooks/lakehouse_mlflow.ipynb -> Run All
```

`Start Demo.bat` never executes the notebook. On a fresh stack MLflow is **empty** until someone clicks Run All.

UIs: MLflow `:5000`, Vault `:8200/ui` (token `lakehouse-dev-root`), Jupyter `:8888`, MinIO `:9001` (`minioadmin`/`minioadmin`), Nessie `:19120`, Dremio `:9047` (`admin123`/`admin123`).

Modern profile UIs: Trino `:8080`, Superset `:8088` (`admin`/`admin`), Airflow `:8085` (`admin`/`admin`), Streamlit `:8501`, Postgres `:5433` (`lakehouse`/`lakehouse`).

## Layout

- `docker-compose.yml` - 12 services, 11 volumes. `Dockerfile.spark`, `Dockerfile.mlflow` - the only custom images; Jupyter lives inside the Spark container.
- `conf/spark-defaults.conf` - Nessie catalog + memory limits.
- `jobs/ingest.py` - two batches -> two Nessie commits (2,000 then 2,500 rows, asserted). `jobs/make_data.py` - deterministic generator.
- `notebooks/lakehouse_mlflow.ipynb` - training, MLflow logging, `champion` alias.
- `setup/` - the one-shot scripts: `vault_init.sh`, `vault_fetch.sh`, `minio_provision.sh`, `temp_creds_demo.sh`, `dremio_bootstrap.ps1`, `dremio_autologin.ps1`, `enable_mlflow_assistant.py`.
- `Tableau Driver/` (space in the name), `Tableau_Churn_Dashboard.twb`, `assets/` (dashboard + logos).
- Docs/decks: `README.md` (reference), `START HERE.md` (setup), `Presentation_Script.md`, `MLflow_Exact_Stack_V2_Presentation.pptx` (8 slides), `STS&Vault.pptx` + `STS&Vault_Script.md` (9 slides: identity + credential lifetime).

## Architecture

CSV -> Spark ingest -> Parquet in MinIO -> Iceberg table -> Nessie commits -> the same table read by Dremio (-> Tableau) and by Spark (-> Jupyter -> MLflow). Vault issues each service its own identity and its own bucket-scoped MinIO key.

Pinned versions: Spark 3.5.9, Iceberg 1.11.0, Nessie 0.109.0, MLflow 3.17.2, Dremio 26.0.5, `hashicorp/vault:2.2.2`, plus MinIO/aws-cli digests. Do not bump casually; the MLflow assistant patch fails the build if 3.17.2 moves.

## Rules that will bite

- `.bat` files must stay **CRLF + ASCII**; `.sh` files are mounted into Linux containers and must stay **LF**. `.gitattributes` enforces both - never rewrite them with the wrong endings.
- Profiles: plain `docker compose config` reports **11 services / 11 volumes** (the `dremio` profile without Dremio), `--profile dremio` gives **12**, `--profile modern` gives **18 services / 15 volumes**. The launchers pass the profile; a "missing" service is not a bug.
- The `modern` profile must never start in the `dremio` profile: Trino, Superset, Airflow, Postgres and Streamlit all carry `profiles: ["modern"]`, so plain `up` leaves them out on purpose.
- Default profile: six running (`vault`, `minio`, `nessie`, `mlflow`, `spark`, and Dremio only under `--profile dremio`) + six one-shots (`vault-init`, `minio-init`, `minio-provision`, `nessie-creds`, `mlflow-creds`, `dremio-creds`).
- `--profile modern` adds seven running (`postgres`, `trino`, `superset`, `airflow`, `streamlit` plus their `trino-creds` one-shot and the `superset-bootstrap` one-shot). Trino, Superset, Airflow, Postgres and Streamlit never run in the dremio profile.
- The launcher is `Modern Demo.bat`; it starts the same Vault/MinIO/Nessie/MLflow/Spark core, then the four new tools, seeds Superset, and opens the tabs.
- `depends_on` is load-bearing: `vault` -> `vault-init` -> `minio-provision` -> `*-creds` -> consumers. `vault-init` is the only container holding the root token; it exits before any consumer starts.
- Vault is **dev mode**: in-memory, so `restart vault` empties it. `vault-init` restores each key from the `s3seed` volume instead of rotating it, which keeps the running MinIO users valid. Keys only rotate if `s3seed` is deleted, and then consumers must be recreated (`up -d --force-recreate nessie mlflow`).
- KV v2 policy paths are written relative to the mount (`secret/data/<path>`); `secret/data/secret/...` fails closed and once rendered **empty** keys while the sidecar still exited 0. `vault_fetch.sh` now aborts on an empty read.
- Nessie needs dotted Quarkus properties via `env "nessie.catalog.secrets.access-key.name=..."` - dash cannot export dotted names. In compose, shell variables need `$$VAR` or Compose interpolates them first.
- MinIO rejects a service-account expiry under 15 minutes (`invalid service account expiration`); `temp_creds_demo.sh` defaults to 20.
- Dremio is ready only when an unauthenticated `GET /api/v3/catalog` returns **401**; the port answers HTTP ~25 s earlier and a bootstrap in that window returns 400 - the same status as "user already exists".
- Dremio's Nessie source key comes from the `dremio-creds` sidecar, not `.env`, and is **read-only** on `warehouse` (`dremio-svc`). `awsRootPath`, not `rootPath`.
- Dremio heap needs 4 GB; Spark driver 768 MB, Nessie 512 MB, MLflow `--workers=1` are deliberate. On 8 GB, keep WSL at 6 GB and never run the notebook and Dremio at once.
- MLflow tracking store is `sqlite:///mlflow.db` in the container's `/mlflow`; artifacts go to MinIO. Champion is `models:/churn_classifier@champion`. V2 logs `training_nessie_commit` (V1 used `training_snapshot_id` - never cross-copy).
- Jupyter and MLflow have no auth; local only, never expose the ports.
- On Windows, Git Bash converts container paths: prefix `MSYS_NO_PATHCONV=1` for `/workspace/...` and `/temp-creds-demo.sh`. `findstr /x` never matches `docker compose ps`; use plain `findstr <name>`. `grep -c $'\r'` is unreliable - check endings with Python byte counts.

## Modern profile: what bit us

- Trino 2.x images look for `/usr/lib/trino/etc`, not `/etc/trino`; the bind mount must point there or it restart-loops with `etc directory is missing`.
- Trino reads Iceberg through Nessie's REST endpoint at `http://nessie:19120/iceberg` with `iceberg.catalog.type=rest` and `fs.native-s3.enabled=true`; the S3 pair arrives as `AWS_ACCESS_KEY_ID`/`AWS_SECRET_ACCESS_KEY` from its own Vault sidecar, and `trino-svc` is **read-only** on `warehouse`.
- Superset lives at `/app/superset` in the image. Mount the config at `/app/pythonpath/superset_config.py`; mounting anything over `/app` hides the package and every command fails with `No module named 'superset'`.
- The Airflow image's entrypoint is the `airflow` CLI, so a shell script has to replace it (`entrypoint: ["/bin/bash", "-c"]`), otherwise `airflow /bin/bash -c ...` is parsed as an unknown subcommand.
- Airflow on SQLite: the default 120 s gunicorn-master timeout kills the webserver on a cold start. `AIRFLOW__WEBSERVER__WEB_SERVER_MASTER_TIMEOUT=600` fixes it; port 8793 in the logs is the scheduler's log server, not the UI.
- Superset's API wants a session cookie plus `X-CSRFToken`; and list endpoints take rison, so `?q=(page_size:100)` with a colon, not `=`. Chart creation wants `datasource_id` + `datasource_type`, not `datasource`.
- The ETL DAG writes the marts into Postgres (`mart_churn_by_contract`, `..._tenure_group`, `..._internet_service`); Superset reads those through the `Marts Postgres` connection and the lakehouse through `Lakehouse Trino`.

## Service-to-service identity (the part the teacher asked for)

Built: dev-mode Vault, one AppRole + one read-only KV path + one bucket-scoped MinIO user per consumer (`nessie-svc` rw on `warehouse`, `mlflow-svc` rw on `mlflow`, `dremio-svc` ro on `warehouse`), plus `*-creds` sidecars that render only their own key. `setup/temp_creds_demo.sh` / `Show STS.bat` show a service identity exchanged for a MinIO service account with an expiry that still cannot exceed its parent's permissions, then revoked.

Not built on purpose: token renewal/rotation/revocation, dynamic secrets, mTLS, orchestrator-delivered `role_id`/`secret_id`. Do not describe these as existing. The MinIO root pair now serves only `minio`/`minio-init` and a loud fallback in `dremio_bootstrap.ps1`.

## Do not delete or revert

`setup/dremio_bootstrap.ps1`, `setup/dremio_autologin.ps1`, `setup/vault_init.sh`, `setup/vault_fetch.sh`, `setup/minio_provision.sh`, `setup/temp_creds_demo.sh`, `Show STS.bat`, the `[3b/5]`/`[3c/5]`/`[3d/5]` calls in `Start Demo.bat`, and the `vault*`/`*-creds` services. They implement the teacher-requested autologin and the Vault work. If a task seems to require removing them, stop and ask. A stale clone can make them look absent - check `git show origin/main:setup/dremio_bootstrap.ps1` first.

Do not auto-run the notebook and do not build a landing page: both were considered and rejected. (Superset was also rejected once, then the professor asked for it explicitly; it now lives behind the `modern` profile and must never start in the `dremio` profile.)

## Verification

Verification means running it, not reading it.

Modern profile, verified on 2026-12-10:

- `docker compose --profile modern config` passes.
- Trino sees the table: `SELECT count(*) FROM iceberg.lakehouse.churn_features` -> 2500.
- Trino federates: `SELECT count(*) FROM postgresql.public.mart_churn_by_contract` -> 3.
- Superset answers `/health`, has 2 connections, 2 datasets, 4 charts; `POST /api/v1/chart/data` returned rows for every chart.
- Airflow `/health` is 302 at `/`; `airflow dags test churn_marts` extracted 10 rows via Trino and loaded 3/4/3 rows into the mart tables.
- Streamlit `/_stcore/health` answers 200, and its own Trino connection returns 2500 rows.

1. `docker compose --profile dremio config` passes.
2. Core endpoints answer: MLflow `/health`, Jupyter `/api`, Nessie `/api/v2/trees/main`, MinIO `/minio/health/live`, Vault `/v1/sys/health`.
3. Nessie `main` matches `state/ingest_summary.json` after ingestion; the table is 2,500 rows in both Spark and Dremio.
4. All six one-shots exit 0; each AppRole reads only its own path (403 elsewhere/write); each MinIO user reaches only its own bucket; `temp_creds_demo.sh` issues, proves bucket-scoping, then revokes.
5. MLflow shows 2 runs (`rf-100` better, ~0.80 ROC AUC) and `@champion` on version 1.
6. A second `up` does not duplicate the Dremio user or Nessie source.

Known-unverified, do not claim otherwise: the `dremio_autologin.ps1` browser sign-in has never run against the real Dremio/MinIO login pages (it is tested only against a dummy form - it is proven when it prints both `signed in.` lines); no 16 GB machine or clean-machine run has been tested; the Tableau driver copy and password prompt stay manual.

Any behaviour change must update `README.md`, `START HERE.md`, `Presentation_Script.md` and this file together. `STS&Vault_Script.md` is pinned to `temp_creds_demo.sh`: change both or neither.

## Git

- `git pull --ff-only` before editing. If a push is rejected, pull and rebase. **Never force-push `main`.**
- **No AI attribution:** no `Co-Authored-By`, no "Generated with", no emoji signature.
- Every push to `main` runs `.github/workflows/telegram-commit.yml`, which posts the commit body to the team's Telegram group. Test the bot with `.github/workflows/telegram-send.yml` (`workflow_dispatch`, `message` input) - never a throwaway commit, and keep bodies short because the group reads them.
- `.env` is untracked (Dremio credentials, optional port/model overrides). `notebooks/lakehouse_mlflow.ipynb` and `state/ingest_summary.json` change every run; do not commit that churn unless the change is intentional.
- Public repo: `https://github.com/ThearaGithub/mlflow-exact-stack-v2` - the complete clone source, including the third-party Dremio JDBC jar and the generated chart.

## Outside this repo

`../MLflow PIP Only V1/` and `../Paper Presentation/` are frozen submitted artifacts - do not edit or sync changes into them. The practicum course files (a separate Smart Food Ordering project) live outside this repo at `PP/Project Practicum I/`; do not mix them in here.
