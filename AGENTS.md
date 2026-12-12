# AGENTS.md - MLflow Exact Stack V2

Scope: this repository only. `../MLflow PIP Only V1/` and `PP/Project Practicum I/` are separate deliverables with their own rules; do not carry Docker/Vault instructions out of here, or their conventions in.

Product: a working Docker demo of the professor's lakehouse diagram (paper 2310.08697), not a churn-prediction product. The churn CSVs are the test load that proves one Iceberg table serves a BI dashboard and trains a model, with MLflow binding each model to a Nessie commit. Verified on one 8 GB Windows laptop; anything untested is marked below.

There is no unit-test suite and no linter config. The Docker checks below are the test suite; run them instead of looking for `pytest` or `npm test`.

## Commands

```bash
"Modern Demo.bat"        # Windows launcher: up --build, wait for UIs, ingest if the lakehouse is empty, seed Superset, open tabs
"Reset Demo.bat"         # destructive: down -v, wipes all 13 volumes
"Show STS.bat"           # temporary-credential demo against a LIVE stack

docker compose --profile modern up -d --build
docker compose --profile modern config                          # 17 services / 13 volumes
docker compose --profile modern run --rm superset-bootstrap      # re-seed charts + dashboard (idempotent)
docker compose exec -T spark spark-submit --master "local[2]" /workspace/jobs/ingest.py
docker compose --profile modern down -v --remove-orphans
```

Two checks that prove more than reading files:

```bash
docker compose --profile modern exec trino trino --catalog iceberg --schema lakehouse \
  --execute 'SELECT count(*) FROM churn_features'            # 2500
docker compose --profile modern exec airflow airflow dags test churn_marts
# "extracted 10 aggregate rows", then 3/4/3 rows into the Postgres marts
```

The launcher decides whether to ingest with a different probe: `SELECT 1 FROM iceberg.lakehouse.churn_features LIMIT 1` through Trino. It does **not** compare `state/ingest_summary.json`. The ingest job appends when the table exists, so a hash mismatch would load the two batches a second time and trip the 2,000 / 2,500 row asserts.

MLflow runs are **never** automatic: Jupyter -> `notebooks/lakehouse_mlflow.ipynb` -> Run All. A fresh stack has zero runs until someone clicks it.

UIs, all bound to localhost: Trino `:8080` (no auth), Superset `:8088` (`admin`/`admin`), Airflow `:8085` (`admin`/`admin`), Streamlit `:8501`, Postgres `:5433` (`lakehouse`/`lakehouse`), MLflow `:5000`, Vault `:8200` (token `lakehouse-dev-root`), Jupyter `:8888`, MinIO `:9001` (`minioadmin`/`minioadmin`), Nessie `:19120`. Jupyter and MLflow have no auth; never publish these ports.

## Layout

- `docker-compose.yml`: 10 services / 9 volumes plain (ML core), 17 / 13 with `--profile modern`. Five services carry `profiles: ["modern"]`, so plain `up` omits them on purpose; the launcher passes the profile.
- `jobs/ingest.py`: two batches -> two Nessie commits (2,000 then 2,500 rows, asserted). `jobs/make_data.py` regenerates the CSVs; `state/ingest_summary.json` holds the last commit hashes.
- Modern profile code: `conf/trino/` (`config/node/jvm.properties` + `catalog/{iceberg,postgresql}.properties`), `conf/superset/superset_config.py`, `dags/churn_marts.py`, `apps/streamlit/app.py`, `setup/postgres_init.sql`, `setup/superset_bootstrap.py`.
- Identity code: `setup/vault_init.sh`, `vault_fetch.sh`, `minio_provision.sh`, `temp_creds_demo.sh` plus the `vault*` / `*-creds` services.
- Docs: `README.md` (reference, has the screenshots), `START HERE.md` (setup), `Presentation_Script.md` (one section per slide), `MLflow_Exact_Stack_V2_Presentation.pptx` (8 slides, slide 4 is "the new four"), `STS&Vault.pptx` + `STS&Vault_Script.md`. `1. Introduction to PRISM.pptx` is the paper intro, not part of the demo.

## Architecture

CSV -> Spark ingest -> Parquet + Iceberg in MinIO -> Nessie commits -> the same table read by Trino (Superset, Streamlit, and Airflow writing Postgres marts) and by Spark (Jupyter -> MLflow). Vault gives each consumer its own AppRole, its own KV path and its own bucket-scoped MinIO key.

Pins: Spark 3.5.9, Iceberg 1.11.0, Nessie 0.109.0, MLflow 3.17.2, Superset 4.1.2, Airflow 2.10.5, Vault 2.2.2, `postgres:16-alpine`, Trino 484 by digest, plus MinIO/aws-cli digests. The MLflow assistant patch is tied to 3.17.2 and fails the build on a version bump.

## Rules that will bite

- `.bat` files must stay **CRLF + ASCII**; `.sh` files are mounted into Linux containers and must stay **LF**. `.gitattributes` enforces both. Check with Python byte counts, not `grep -c $'\r'`.
- `depends_on` is load-bearing: `vault` -> `vault-init` -> `minio-provision` -> `*-creds` -> consumers. `vault-init` is the only container holding the root token and exits before any consumer starts.
- Vault is **dev mode** (in-memory): `restart vault` empties it. `vault-init` restores each key from the `s3seed` volume instead of rotating, which keeps running MinIO users valid. Keys only rotate when `s3seed` is deleted, and then consumers must be recreated (`up -d --force-recreate nessie mlflow`).
- KV v2 policy paths are resolved relative to the mount (`secret/data/<path>`). A doubled `secret/data/secret/...` once rendered **empty** keys while the sidecar still exited 0; `vault_fetch.sh` now aborts on an empty read.
- Nessie needs dotted Quarkus properties through `env "nessie.catalog.secrets.access-key.name=..."` because a shell cannot export dotted names. In compose, shell variables need `$$VAR` or Compose interpolates first.
- MinIO refuses a service-account expiry under 15 minutes (`invalid service account expiration`); `temp_creds_demo.sh` defaults to 20.
- Memory tuning is deliberate: Spark driver 768 MB, Nessie 512 MB heap + 32 MB cache, MLflow `--workers=1`, Trino 1 GB heap, WSL capped at 6 GB. MLflow is the heaviest container (about 1.7 GB with the modern profile up); stop it when only the BI path is needed.
- MLflow tracking store is `sqlite:///mlflow.db` inside the container's `/mlflow`, artifacts go to the `mlflow` bucket, champion is `models:/churn_classifier@champion`. V2 logs `training_nessie_commit`; V1 used `training_snapshot_id` - never cross-copy.
- On Git Bash, prefix `MSYS_NO_PATHCONV=1` for `docker exec`/`cp` with container paths (`/workspace/...`, `/temp-creds-demo.sh`). `findstr /x` never matches `docker compose ps` output; use plain `findstr <name>`.

## Modern profile traps

- Trino 2.x images look for `/usr/lib/trino/etc`, not `/etc/trino`; the bind mount must point there or it restart-loops with `etc directory is missing`.
- Trino reads Iceberg through Nessie at `http://nessie:19120/iceberg` with `iceberg.catalog.type=rest` and `fs.native-s3.enabled=true`; the S3 pair arrives as `AWS_ACCESS_KEY_ID`/`AWS_SECRET_ACCESS_KEY` from its own sidecar, and `trino-svc` is **read-only** on `warehouse`.
- Superset lives at `/app/superset` in the image. Mount the config at `/app/pythonpath/superset_config.py`; mounting anything over `/app` hides the package and every command dies with `No module named 'superset'`.
- Charts must be `viz_type: "dist_bar"`. Plain `"bar"` in 4.1 is the legacy *time-series* bar and fails at render time ("Datetime column not provided"); `"echarts_timeseries_bar"` also needs a temporal x-axis, and `contract` is categorical.
- A dashboard only gets its charts through the **PUT** path: `DashboardDAO.set_dash_metadata` rebuilds `dashboard.slices` from `json_metadata.positions[*].meta.chartId`. Sending only `position_json` renders the layout with "There is no chart definition associated with this component". Creation never attaches charts, so `superset_bootstrap.py` creates and then PUTs.
- Superset's API needs a session cookie plus `X-CSRFToken`, and list endpoints take rison: `?q=(page_size:100)`, not `=`. Chart creation wants `datasource_id` + `datasource_type`, not `datasource`.
- The Airflow image's entrypoint is the `airflow` CLI, so a shell step must replace it (`entrypoint: ["/bin/bash", "-c"]`), or `airflow /bin/bash -c ...` is parsed as an unknown subcommand. On SQLite the default 120 s gunicorn-master timeout kills the webserver on a cold start; `AIRFLOW__WEBSERVER__WEB_SERVER_MASTER_TIMEOUT=600` fixes it. Port 8793 in the logs is the scheduler's log server, not the UI. Without `AIRFLOW__WEBSERVER__SECRET_KEY` the webserver generates a random key per start, so a browser cookie from before a restart no longer verifies, the session arrives empty and the login form answers `The CSRF session token is missing`; the compose file now pins `${AIRFLOW_SECRET_KEY:-lakehouse-dev-airflow-secret}`. A recreated container also finds `airflow-webserver.pid` on the `airflow-data` volume and refuses to start (`Already running on PID ...`), so the command removes the stale pid files first.
- The ETL DAG writes `mart_churn_by_contract`, `..._tenure_group`, `..._internet_service` into Postgres; Superset reaches them through the `Marts Postgres` connection and the lake through `Lakehouse Trino`.

## Docs and decks

- `README.md` is stale on the decks: it still says both are 9 slides and that the V2 deck has "no separate script". Truth: both decks are 8 slides, and `Presentation_Script.md` carries one section per slide.
- Every slide carries a section label (`01   -   ARCHITECTURE`, with a middle dot in the deck) and a page number as two separate text boxes. Removing a slide means renumbering both on every later slide, not only deleting.
- The MLflow slide (slide 5, `04 - THE MLFLOW LAYER`) holds `<training-hash>` / `<current-hash>` slots. Never paste real commit hashes there; a reset issues new hashes.
- Edit `.pptx` with python-pptx (1.0.2 is installed). There is no LibreOffice here, so you cannot render a slide to check it: read the text back and say you did not view the layout.
- PowerPoint keeps a `~$<name>.pptx` lock while the deck is open, and a write then fails with `Device or resource busy`. Close PowerPoint first. `~*` is gitignored, so the lock file never shows in `git status`.

## Service-to-service identity (what the teacher asked for)

Built: dev-mode Vault, one AppRole + one read-only KV path + one bucket-scoped MinIO user per consumer (`nessie-svc` rw on `warehouse`, `mlflow-svc` rw on `mlflow`, `trino-svc` ro on `warehouse`), plus `*-creds` sidecars that render only their own key. `Show STS.bat` / `temp_creds_demo.sh` exchange a service identity for a MinIO service account with an expiry that cannot exceed its parent's rights, then revoke it.

Not built, so never describe it as existing: rotation, revocation beyond the demo, dynamic secrets, mTLS, orchestrator-delivered credentials. The MinIO root pair serves only `minio`/`minio-init`.

## Do not delete, do not restore

Keep `setup/vault_init.sh`, `vault_fetch.sh`, `minio_provision.sh`, `temp_creds_demo.sh`, `superset_bootstrap.py`, `conf/trino/`, `conf/superset/`, `dags/churn_marts.py`, `apps/streamlit/app.py`, `Show STS.bat` and the `vault*`/`*-creds` services: they implement the requested Vault work and the four tools. If a task seems to require removing them, stop and ask; a stale clone can make them look absent, so check `git show origin/main:<path>` first.

The Dremio + Tableau branch was removed on purpose on 2026-12-10 (owner's decision). Do not restore `Start Demo.bat`, `Tableau_Churn_Dashboard.twb`, `Tableau Driver/`, `setup/dremio_*.ps1` or a `dremio` profile. Both decks and the script now say Trino/Superset; `Lakehouse_Explainer.png` still draws the old diagram, which is the one known mismatch.

Do not auto-run the notebook and do not build a landing page: both were considered and rejected.

## Verification

Verification means running it. Checked on 2026-12-10 with `--profile modern` up:

- `docker compose --profile modern config` passes.
- Core endpoints answer: MLflow `/health`, Jupyter `/api`, Nessie `/api/v2/trees/main`, MinIO `/minio/health/live`, Vault `/v1/sys/health`.
- Trino returns 2500 rows from `iceberg.lakehouse.churn_features` and federates: `SELECT count(*) FROM postgresql.public.mart_churn_by_contract` -> 3.
- Superset has 2 connections, 2 datasets, 4 charts; `POST /api/v1/chart/data` returns rows for each, and the dashboard renders all four in a browser (no error cards) - that is where `assets/*.png` came from.
- Airflow `airflow dags test churn_marts` loads 3/4/3 rows; `/health` is 200 and `/` redirects. After the 2026-12-12 fix a cookie issued before `docker compose restart airflow` still logs in.
- Streamlit `/_stcore/health` answers 200 and its own Trino connection returns 2500 rows.
- Nessie `main` matches `state/ingest_summary.json` after ingestion.
- The five one-shots exit 0; each AppRole reads only its own path (403 elsewhere or on write); each MinIO user reaches only its own bucket; `temp_creds_demo.sh` issues, proves scoping, revokes.
- A second `up` duplicates neither users, datasets, charts nor the dashboard.
- MLflow shows 2 runs (`rf-100` better, ~0.80 ROC AUC) and `@champion` on version 1.

Known-unverified, do not claim otherwise: the modern services have never been cold-started together from `down -v`; the browser check ran after a manual `superset-bootstrap`, not on fresh volumes; no 16 GB or clean machine has been tested; the trimmed 8-slide deck was checked by reading its text, never opened in PowerPoint.

Behaviour changes must update `README.md`, `START HERE.md`, `Presentation_Script.md` and this file together. `STS&Vault_Script.md` is pinned to `temp_creds_demo.sh`: change both or neither.

## Git and docs

- `git pull --ff-only` before editing; rebase if a push is rejected. **Never force-push `main`.**
- **No AI attribution**: no `Co-Authored-By`, no "Generated with", no emoji signature.
- Every push to `main` runs `.github/workflows/telegram-commit.yml`, which posts the commit body to the team's Telegram group: keep bodies short. Test the bot with `telegram-send.yml` (`workflow_dispatch`, `message` input), never with a throwaway commit.
- `.env` is untracked (MinIO root pair, port and model overrides). `notebooks/lakehouse_mlflow.ipynb` and `state/ingest_summary.json` change on every run; commit that churn only when intentional.
- Public repo: `https://github.com/ThearaGithub/mlflow-exact-stack-v2`.
- The owner dislikes em dashes and AI-sounding prose in these docs; write plain sentences and keep new text free of em dashes.
