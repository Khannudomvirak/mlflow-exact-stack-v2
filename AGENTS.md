# AGENTS.md — Lakehouse + MLflow Project

## What this project is

Group 6 follow-up for paper **2310.08697** and the professor's question:

> Where does MLflow fit in a data lakehouse, and how would you build it?

The deliverable is a working demo of the exact architecture, not a production churn-prediction product. The lakehouse stores and versions the data; MLflow records which data version trained each model; Dremio and Tableau provide the BI path.

The presentation has been recorded and is complete. Treat the current demo as the archived working version unless the user explicitly asks for changes.

## Workspace

The active session runs from `C:\Theara\YEAR 3\SEMESTER 1\PP`, not from `PP\Data Lakehouse` (moved 2026-11-22). The repo is reached as `Data Lakehouse/MLflow Exact Stack V2`. Moving a session only changes its directory pointer; no files or history are copied.

This repo's `AGENTS.md` is the **only** one. Do not create or keep a second copy at the workspace root `PP\` - it is outside the repo, never commits, and goes stale. If an init/setup step offers to write `PP\AGENTS.md`, update this file instead.

## Current public repo

- Repository: <https://github.com/ThearaGithub/mlflow-exact-stack-v2>
- Visibility: public
- Branch: `main`
- The repo contains the **complete V2 folder**: 43 tracked files on `main`, including the Dremio JDBC jar, runtime state, generated chart, decks, scripts, explainer, workbook, the Vault setup scripts, `.gitattributes`, and `AGENTS.md`.
- The repo is the source of truth for the V2 demo. Clone it with:

```bash
git clone https://github.com/ThearaGithub/mlflow-exact-stack-v2.git
```

- Normal update on any machine:

```bash
git pull --ff-only
```

- Force local to match the cloud only when local edits can be discarded:

```bash
git fetch origin
git reset --hard origin/main
git clean -fd
```

The public repo includes a third-party Dremio JDBC jar. The user explicitly accepted that for easy cloning; check its license before any further redistribution.

### Pull request history

All earlier work is merged into `main`; only `main` exists locally and on `origin`. Do not assume any PR is still open — check `git log` or GitHub.

- Merged: `fix/launcher-ollama-probe` (#1), `feat/vault-minio-secrets` (#2), `fix/docker-desktop-path` (#3), `docs/agents-pr-status`, `feat/vault-service-identities` (#4), `docs/vault-week-summary` (#5), and `feat/sts-vault-deck` (#7, merged 2026-12-05). PR #6 (`docs/agents-current-state`) was **closed unmerged** as superseded, not merged.
- PRs originated from the `Khannudomvirak` fork into `ThearaGithub/mlflow-exact-stack-v2` `main`. There is no `gh` CLI: PR bodies go through the REST API with a token taken from `git credential fill`.
- **History was rewritten on 2026-12-05** (author emails corrected, Codebuff trailers removed) and force-pushed with the user's approval. Hashes from before that rewrite no longer match `main`. Old hashes still render because GitHub keeps `refs/pull/*/head` and the fork permanently; that residue is expected and cannot be fixed from this repo - do not rewrite history again to chase it.

## One-sentence mental model

Vault issues each service its own identity and credentials; MinIO stores files; Iceberg turns them into versioned tables; Nessie versions the catalog; Spark and Dremio read the same tables; Jupyter trains models; MLflow links each model to the exact data commit; Tableau visualizes the BI path.

## Layout

- `Data Lakehouse/MLflow Exact Stack V2/` — active deliverable and Git repo.
- `Data Lakehouse/MLflow PIP Only V1/` — frozen first pip-only demo. **Do not edit or sync V2 changes into it.**
- `Data Lakehouse/Paper Presentation/` — original graded deck, paper PDF, and rehearsal material. **Frozen.**
- V2 files:
  - `docker-compose.yml` — Vault, MinIO, Nessie, MLflow, Spark/Jupyter, Dremio profile.
  - `Dockerfile.spark`, `Dockerfile.mlflow` — pinned images.
  - `conf/spark-defaults.conf` — Nessie catalog and memory tuning.
  - `data/churn_batch_1.csv`, `data/churn_batch_2.csv` — synthetic source data.
  - `jobs/ingest.py` — Spark ingestion and two Nessie commits.
  - `jobs/make_data.py` — deterministic data generator.
  - `notebooks/lakehouse_mlflow.ipynb` — training, MLflow logging, registry alias.
  - `notebooks/churn_by_contract.png` — generated chart (included in repo).
  - `state/ingest_summary.json` — last-ingest commit hashes and row counts.
  - `Tableau_Churn_Dashboard.twb` — live Tableau workbook over Dremio.
  - `Tableau Driver/` — Dremio JDBC 26.0.5 jar and instructions.
  - `setup/dremio_bootstrap.ps1` — idempotent Dremio provisioning (the admin123 user + Nessie source); called by the launcher. Not required on macOS/Linux.
  - `setup/dremio_autologin.ps1` — Windows: opens a dedicated Chrome/Edge profile and submits the Dremio and MinIO login forms, with a fallback to the normal login pages. Not used on macOS/Linux.
  - `setup/enable_mlflow_assistant.py` — build-time patch for MLflow's beta AI Assistant (see "Invariants and gotchas").
  - `setup/vault_init.sh` — one-shot `vault-init` script: writes the MinIO keys to Vault KV, then a read-only policy and AppRole per consumer plus that role's `role_id`/`secret_id`.
  - `setup/vault_fetch.sh` — one-shot `*-creds` sidecar script: AppRole login, then renders only that service's keys.
  - `setup/minio_provision.sh` — one-shot `minio-provision` script: creates one bucket-scoped MinIO user per service with `mc`.
  - `setup/temp_creds_demo.sh` — run on a live stack to show a service identity exchanged for a short-lived, bucket-scoped credential with an expiry.
  - `Start Demo.bat` — Windows-only full-stack launcher.
  - `Show STS.bat` — Windows-only: runs the temporary-credential demo on a live stack and pauses so the output can be read out loud.
  - `Reset Demo.bat` — Windows-only destructive reset.
  - `START HERE.md` — short universal setup guide.
  - `Presentation_Script.md` — readable speaker script with speaker order.
  - `Lakehouse_Explainer.png` — one-image visual explainer.
  - `MLflow_Exact_Stack_V2_Presentation.pptx` — 8-slide deck; speaker notes are the original talk track, and slide 6 was added after the recording.
  - `Vault_Week_Summary_Presentation.pptx` — 8-slide recap of the Vault week, closing on a Thank You slide.
  - `Vault_Week_Summary_Script.md` — speaker script for that recap deck: 8 slides, 4:00, with Q&A answers.
  - `STS&Vault.pptx` — 9-slide deck for the service-to-service follow-up: identity (Vault) plus the temporary credential.
  - `STS&Vault_Script.md` — speaker script for that deck: 5:00, four speakers, with Q&A answers.
  - `README.md` — technical reference.
  - `AGENTS.md` — this file.

## Data

The data is **synthetic**, not real customer data and not a real churn study.

| Column | Meaning |
|---|---|
| `customer_id` | Fake customer number |
| `tenure_months` | Customer tenure |
| `monthly_charge` | Monthly bill |
| `support_calls` | Support-call count |
| `contract` | Contract type |
| `internet_service` | Internet service type |
| `churned` | Target: 1 = churned, 0 = stayed |

- Batch 1: **2,000 rows**
- Batch 2: **500 new rows**
- Current table after both commits: **2,500 rows**
- No real people, PII, or production credentials.

The data exists to prove the storage/versioning system: two batches create two Iceberg table versions, the model trains on the older commit, and the dashboard reads the current commit.

### Bringing your own data

The demo needs no external data—both batches ship in the repo. If someone brings their own, the contract is a CSV with this header:

`customer_id,tenure_months,monthly_charge,support_calls,contract,internet_service,churned`

- `customer_id` is an ID only; it is not a model feature.
- `churned` must be numeric `0`/`1`.
- The notebook's features are fixed: `tenure_months`, `monthly_charge`, `support_calls`, `contract`, `internet_service`.
- `jobs/ingest.py` hardcodes the two filenames and asserts 2,000 then 2,500 rows. Real data requires editing those paths/assertions or keeping the same row counts.
- The existing chart groups contracts as `month-to-month`, `one-year`, `two-year`; other labels train but may leave chart groups empty.

There is no upload UI and no auth: Spark reads the CSV from `data/`. "Using" the project means running the lifecycle, not submitting data to a service.

## Architecture and flow

```text
CSV batches
   -> Spark ingestion
   -> Parquet files in MinIO (S3-compatible)
   -> Iceberg table metadata and snapshots
   -> Nessie catalog commits
        -> Dremio reads current table -> Tableau dashboard
        -> Spark reads same table -> Jupyter -> MLflow
```

- **Vault** = dev-mode secret store; gives each consumer its own AppRole identity and its own bucket-scoped MinIO key.
- **MinIO** = S3-compatible object storage.
- **Iceberg** = table format on Parquet (schema, snapshots, ACID, time travel).
- **Nessie** = catalog with Git-style commits for the whole warehouse.
- **Spark** = ingestion and ML compute.
- **JupyterLab** = notebook environment.
- **MLflow** = run tracking, model registry, champion alias, data-version lineage.
- **Dremio** = SQL/BI engine.
- **Tableau** = dashboard frontend.

There are two reads of the **same table**, not duplicate copies for BI and ML.

### Expected data versions

- Commit A: 2,000 rows (training version).
- Commit B: 2,500 rows (current/main version).

The notebook trains `rf-100` and `rf-300`, logs `training_nessie_commit = A`, metrics, model artifacts, and sets the `champion` alias. `rf-100` is the better model in the verified run (ROC AUC about 0.799 vs 0.785) and is registry version 1; the alias points to it.

## Run on Windows

Requirements: Docker Desktop with WSL2, about 10 GB free disk for images, and free ports `5000`, `8200`, `8888`, `9000`, `9001`, `19120`, `9047`, `31010`, `32010`.

1. Double-click `Start Demo.bat`.
2. It starts Docker Desktop if needed, starts the full Dremio profile, waits for services, ingests if Nessie does not match `state/ingest_summary.json`, and opens the UIs. It no longer opens the deck; that is a manual double-click.
   Its Ollama step is a 2-second HTTP probe of `http://127.0.0.1:11434/api/tags` and never runs `ollama serve`; a foreground server there once blocked the script before `[5/5]`, so a run could end with no tabs open (fixed 2026-11-25). Ollama is optional and stays manual, as in README.
3. On a fresh machine or after a reset, open Jupyter and click **Run All** once to create the two MLflow runs and the `v1` champion.
4. Dremio provisions itself on start (below); set up Tableau once.

The launcher probes Docker Desktop at `%ProgramFiles%\Docker\Docker\Docker Desktop.exe`, then the per-user `%LOCALAPPDATA%\Programs\DockerDesktop\Docker Desktop.exe`, then `%LOCALAPPDATA%\Docker\Docker Desktop.exe`; all three install locations are supported.

`Reset Demo.bat` wipes the eleven Docker volumes: MinIO data, Nessie catalog, MLflow database, Dremio data, and the seven Vault volumes (`approle-nessie`, `approle-mlflow`, `approle-dremio`, `s3-creds-nessie`, `s3-creds-mlflow`, `s3-creds-dremio`, `s3seed`). A stack created before the per-service volumes can also leave an unused `vault-creds` volume behind; `down -v` removes it. Vault itself is in-memory, so it starts empty anyway. It does not delete host files.

### Distribution for friends (Windows-first)

Most users are on Windows and that path is the best supported:

- They install only **Docker Desktop with WSL2**. Vault, MinIO, Nessie, Spark/Jupyter, MLflow and Dremio all run as containers.
- Clone the public repo or use GitHub's **Code -> Download ZIP**. `Start Demo.bat` resolves its own folder with `%~dp0`, so the folder name and location do not matter.
- There are no hardcoded machine paths in the launchers, compose file, jobs, or notebook; docs use `%USERPROFILE%` placeholders only.
- First run still needs notebook **Run All** and optionally Tableau; Dremio provisions itself on start.
- Requirements: ~10 GB free disk, 8 GB RAM minimum (16 GB comfortable), the ports listed above, and firewall permission for Docker.

## Run on macOS or Linux

There is no portable `.bat` launcher. Use Docker Compose directly; the stack is the same.

```bash
docker compose --profile dremio up -d --build

# Wait until these answer:
curl -f http://localhost:5000/health
curl -f http://localhost:8888/api
curl -f http://localhost:19120/api/v2/trees/main
curl -f http://localhost:9000/minio/health/live
curl -f http://localhost:8200/v1/sys/health
```

If the lakehouse is empty, or the Nessie commit does not match `state/ingest_summary.json`, create the two versions:

```bash
docker compose exec -T spark spark-submit --master "local[2]" /workspace/jobs/ingest.py
```

Then open:

- JupyterLab: <http://localhost:8888/lab/tree/notebooks/lakehouse_mlflow.ipynb>
- MLflow: <http://localhost:5000>
- MinIO: <http://localhost:9001> (`minioadmin` / `minioadmin`)
- Vault: <http://localhost:8200> (token `lakehouse-dev-root`; dev mode)
- Nessie: <http://localhost:19120/api/v2/trees/main>
- Dremio: <http://localhost:9047>

On macOS use Docker Desktop. On Linux use Docker Engine plus Compose v2. Do not rely on host Python; the demo runs in containers. Tableau Desktop is available on Windows/macOS but not Linux; the Dremio web UI still works on Linux.

Reset on macOS/Linux:

```bash
docker compose --profile dremio down -v --remove-orphans
```

Then start again and run ingestion once. The notebook still needs **Run All** once for MLflow.

### Linux capability notes

- The whole Docker stack runs on Linux: Vault, MinIO, Nessie, Spark/Jupyter, MLflow and Dremio. Dremio's UI is at `http://localhost:9047`.
- **Tableau Desktop is the only hard blocker**—there is no Linux build. Opening the `.twb` needs Windows/macOS or a VM.
- Dremio's UI shows **tables and SQL results, not charts**. Visuals come from Tableau, `assets/Tableau_Churn_Dashboard.png`, or the notebook's matplotlib chart.
- PowerPoint desktop is also Windows/macOS-only; LibreOffice Impress or PowerPoint for the web can open the deck.
- `Start Demo.bat` / `Reset Demo.bat` are Windows conveniences; on Linux use the Compose commands above.
- Do not add Metabase/Superset just to replace Tableau on Linux: extra RAM and community connectors with no benefit for the class demo.

## Dremio setup

On Windows `Start Demo.bat` provisions Dremio: `setup/dremio_bootstrap.ps1` creates the `admin123` user and the `nessie` source through the REST API (launcher step `[3b/5]`) before the browser tabs open, so no first-user screen and no source form appear. Credentials are the same word for both: `admin123` / `admin123`. Dremio's rule is 8+ characters with a digit, so `admin` alone is rejected. A `DREMIO_PASSWORD` already in `.env` overrides it, which is how an older machine keeps its password without a reset.

The manual steps below are the fallback only: macOS/Linux, a `Provisioning skipped` line in the console, or an existing `admin123` whose password differs from `.env`.

First time on a fresh machine or after a reset:

1. Open <http://localhost:9047>.
2. Create the admin user with username **`admin123`** and a password of your choice. Keep the username `admin123`; the Tableau workbook stores it.
3. Add **Sources -> Nessie**:
   - Name: `nessie`
   - Endpoint: `http://nessie:19120/api/v2`
   - Nessie authentication: **none**
   - Storage: **AWS**
   - AWS root path: `warehouse` (the fixed prefix already shows `s3://`; do not add a leading slash)
   - Authentication: **AWS Access Key**
   - Access key: `minioadmin`
   - Secret: `minioadmin`
   - Other properties:
     - `fs.s3a.path.style.access=true`
     - `fs.s3a.endpoint=minio:9000`
     - `dremio.s3.compat=true`
   - Uncheck **Encrypt connection**.
4. Test:

```sql
SELECT * FROM nessie.lakehouse.churn_features LIMIT 20;
```

The current table should show 2,500 rows. Dremio's schema tree has been unreliable; custom SQL is the verified path.

### Account lifecycle

- `Start Demo.bat` creates the Dremio account when none exists (`PUT /apiv2/bootstrap/firstuser`). It never modifies an existing account.
- The account lives in the `dremio-data` volume and survives restarts and rebuilds.
- `Reset Demo.bat` runs `down -v`, deleting the account and all Dremio data.
- The bootstrap is idempotent: it logs in first and creates a user only when none exists, so a second start changes nothing.
- Password, name and email can be changed later (admin: Settings -> Users; own password in account settings). The username is `admin123`, and `Tableau_Churn_Dashboard.twb` stores it in its connection, so changing it means editing that file too.
- For custom credentials that survive resets, read them from an untracked `.env`.
- A `dremio-data` volume created before 2026-11-23 predates the bootstrap and can hold an `admin123` whose password is not the one in `.env`; the bootstrap then refuses to change anything. Fix by resetting Dremio only, not the whole stack (verified 2026-11-25).

## Tableau setup

The Dremio JDBC jar is included at:

```text
Tableau Driver/dremio-jdbc-driver-26.0.5.jar
```

Copy it to the Tableau driver folder:

- Windows: `%USERPROFILE%\Documents\My Tableau Repository\Drivers`
- macOS: `~/Documents/My Tableau Repository/Drivers`

Restart Tableau, open `Tableau_Churn_Dashboard.twb`, enter the Dremio `admin123` password, and show the **Churn Dashboard** tab. It has three charts: churn by contract, tenure group, and internet service.

## Presentation

- Deck: `MLflow_Exact_Stack_V2_Presentation.pptx` — 8 slides.
- Original talk track: speaker notes on all 8 slides.
- Readable script: `Presentation_Script.md`.
- Visual explainer: `Lakehouse_Explainer.png`.
- Slide 8 is the Q&A prep.
- `Vault_Week_Summary_Presentation.pptx` + `Vault_Week_Summary_Script.md` are the separate week recap, not the graded deck: same theme, 8 slides, 4:00 across four speakers, ending on a Thank You slide.
- `STS&Vault.pptx` + `STS&Vault_Script.md` are the follow-up to that recap (merged 2026-12-05, PR #7): 9 slides, 5:00 across the same four speakers, covering identity (Vault) plus lifetime (the temporary credential) and ending on Q&A answers. Its facts are pinned to the current demo: three consumers, 20-minute expiry, MinIO's 15-minute floor, "not AWS STS". If `setup/temp_creds_demo.sh` changes, change this script and deck with it.
- Slide 6 (`05 · SECURITY`, "Who is allowed to read what") is the dedicated Vault slide: three cards (identity per service, read only its own secret, own bucket and user) plus a verified-live banner. It was added after the recorded talk, so it exists in the deck and script but not in the original video. Vault also appears on slide 4 (re-measured numbers and a memory row) and in the notes of slides 2, 3, 4, 6, 7 and 8. Keep all of it in step with `Presentation_Script.md`.

Speaker order and timings:

| Speaker | Slides | Section | Target |
|---|---|---|---|
| Khon Sotheara | 1–2 | Opening + architecture | 1:15 |
| Khann Udomvirak | 3–4 | Six pieces + running proof | 1:30 |
| Chea Sela | 5–6 | The MLflow layer + security | 1:45 |
| Theng Sivchheng | 7–8 | Demo + Q&A lead | 1:15 |

Total with the security slide: about 5:45.

All four can join Q&A; Theng leads the close.

Do not hardcode commit hashes in the deck: slide 5 uses `<training-hash>` and `<current-hash>` slots. Read live hashes from the notebook/MLflow.

Plain-language answer if asked what the project is:

> We are building a versioned storage system. The churn data is only the test load: it proves the same table can serve a dashboard and train a model, and MLflow can trace the model back to the exact data version.

## Cross-OS rules

- Use relative paths in docs; the repo is self-contained.
- Keep directory and file names exact, including `Tableau Driver` (space) and `MLflow Exact Stack V2`.
- The core stack is Docker Compose; `.bat` files are Windows conveniences only.
- The `.bat` files must stay **CRLF + ASCII**. Do not rewrite them with LF.
- On macOS/Linux, use `bash` commands shown above; do not assume PowerShell.
- Docker on macOS/Windows uses Docker Desktop; Linux uses Docker Engine with Compose v2.
- Tableau is desktop-only; the core lakehouse, MLflow, Dremio, and notebook run on any Docker host.
- Ports and service names are identical across operating systems.
- The demo credentials are local only: `minioadmin` / `minioadmin`.
- No real secrets belong in this repo.

## Invariants and gotchas

- Versions are pinned deliberately: Spark 3.5.9, Iceberg 1.11.0, Nessie 0.109.0, MLflow 3.17.2, Dremio 26.0.5, plus MinIO/aws-cli digests. Do not bump casually.
- Dremio is behind the `dremio` Compose profile. Plain `docker compose config` reports **11 services and 10 volumes**; add `--profile dremio` to get **12 and 11** (it adds `dremio` and `dremio-data`). `Start Demo.bat` and `Reset Demo.bat` already pass the profile — do not "fix" the supposedly missing service.
- `Start Demo.bat` skips ingestion only when Nessie's `main` commit matches `state/ingest_summary.json`. This preserves an existing demo.
- The launcher does **not** execute the notebook.
- On a preserved stack, do not click **Run All** unless a live run is intentional; it adds model versions and may move `champion`.
- After a reset, click **Run All** once to recreate the two runs and the `v1` champion.
- MLflow default tracking store is `sqlite:///mlflow.db` in the process CWD. In this stack it is the container's `/mlflow/mlflow.db`; artifacts go to MinIO.
- V2 logs `training_nessie_commit`. V1 logs `training_snapshot_id`. Never cross-copy parameter names.
- Loading the champion uses `models:/churn_classifier@champion`.
- The Tableau driver copy, the Tableau password prompt and notebook **Run All** are manual. Dremio's user and Nessie source are provisioned by `Start Demo.bat`.
- Dremio requires a 4 GB heap minimum. Spark driver 768 MB, Nessie 512 MB heap, and MLflow `--workers=1` are deliberate; do not raise them casually.
- On the 8 GB laptop keep WSL at 6 GB (`memory=6GB`, `swap=4GB`) and do not run the Spark notebook and Dremio/Tableau at the same time. On 16 GB, 10 GB is a safe WSL cap; bigger-machine setup is still untested.
- Full stack measured about 3.3 GB of containers before Vault; re-measured 2026-11-28 with Vault at about 3.5 GB (MLflow 1.61, Dremio 1.31, Nessie 0.33, Spark 0.15, MinIO 0.08, Vault 0.06 GB), with roughly 0.5-0.7 GB host RAM free on the 8 GB laptop. Twelve services: six running (`vault`, `minio`, `nessie`, `mlflow`, `spark`, `dremio`), six one-shot jobs that exit (`vault-init`, `minio-init`, `minio-provision`, and the three `*-creds` sidecars).
- The public repo includes the generated chart, runtime state, AGENTS.md, and the third-party Dremio jar because the user explicitly wants a complete clone. Do not silently remove them.
- `Start Demo.bat` creates the Dremio user and Nessie source only when missing; both persist in `dremio-data` and survive restarts and rebuilds.
- Jupyter and MLflow have no authentication in this stack; keep it local-only and never expose the ports publicly.
- The AI Assistant panel is loopback-only upstream (Ollama's provider hardcodes `allows_remote_access = False`) and `PUT /assistant/config` is a DENY route, so the browser cannot enable or configure it. `Dockerfile.mlflow` runs `setup/enable_mlflow_assistant.py` to flag the provider and seed `~/.mlflow/assistant/config.json`, and compose sets `MLFLOW_ENABLE_REMOTE_ASSISTANT=true`. Both are pinned to MLflow 3.17.2 and fail the build if upstream moves. Host Ollama must run with `OLLAMA_HOST=0.0.0.0:11434`, the seeded model must be pulled, and the Assistant's Bash tool runs inside the MLflow container. If the seeded model is not pulled, point the build at an installed tag with `MLFLOW_ASSISTANT_MODEL=<tag>` in the untracked `.env` and rebuild rather than downloading another model (verified 2026-11-25 with `qwen3.5:4b`). Optional: never make the demo depend on it.
- Dremio's UI is a SQL/table tool, not a chart/dashboard tool.

## Teacher feedback: autologin and Vault

Two separate asks; do not merge them into one feature.

### Autologin (reduce typing)

**Decision 2026-11-23: build the Dremio part only.** The user approved a narrow scope and rejected the rest.

| Item | Decision |
|---|---|
| Auto-provision the Dremio `admin123` user (bootstrap REST) | **Build** |
| Auto-add the Dremio `nessie` source (catalog API) | **Build** |
| Auto-submit the Dremio and MinIO browser logins (Chrome/Edge automation) | **Build** — Windows only, with fallback |
| Overridable Dremio password in an untracked `.env` | **Build** |
| Auto-run the notebook (`nbconvert --execute`) | **Rejected** — a manual `Run All` is safer; an auto-run can add runs and move `champion` |
| Landing page for the four UIs | **Rejected** — out of scope; the launcher already opens the tabs |

Why only one service needs a login: of the twelve Compose services, only Dremio has an account anyone creates. MinIO's root login is a single `.env` bootstrap value read by `minio` and `minio-init`; Nessie, MLflow and Dremio fetch their own keys from Vault through their own AppRole (see below); Nessie, MLflow and Jupyter have no auth at all. So "autologin" here is two API calls, not an identity system.

Accepted behaviour:

- `Start Demo.bat` calls the bootstrap after Dremio answers on 9047 and **before** the browser tabs open, so the UI never races the API.
- The bootstrap logs in first; if `admin123` already answers, nothing is created. If no user exists, it calls the first-user endpoint once.
- The Nessie source is created only when `catalog/by-path/nessie` returns 404, so a second start never duplicates it.
- `Start Demo.bat` then runs `setup/dremio_autologin.ps1` (step `[3c/5]` for Dremio, `[3d/5]` with `-Target minio` for MinIO): it drives the real login forms in a dedicated Chrome/Edge profile under `%LOCALAPPDATA%\LakehouseDemo\browser-profile`. On failure it exits non-zero and the launcher opens the normal login tab.
- Credentials are `admin123` / `admin123`, mirrored into `.env` (`DREMIO_USER`, `DREMIO_PASSWORD`) so one file answers both Dremio and Tableau. `.env` stays untracked; values already in it win.
- If `admin123` exists with a different password than `.env` holds, the bootstrap prints a warning and exits without changing anything. Recovery is setting `DREMIO_PASSWORD` or running `Reset Demo.bat`.

Implementation notes, verified live against Dremio 26.0.5 on 2026-11-23:

- `PUT /apiv2/bootstrap/firstuser` creates the first user; `POST` answers 405 with `Allow: OPTIONS,PUT`.
- Readiness is a **401** on an unauthenticated `GET /api/v3/catalog`. The port opens and the server answers HTTP about 25 s earlier, and a bootstrap attempt in that window is rejected with **400** - the same status as "user already exists", which is why the gate cannot be "any HTTP response".
- Login is `POST /apiv2/login`; Dremio 26 returns a short token sent as `Authorization: _dremio<token>` (not a JWT).
- Source existence is `GET /api/v3/catalog/by-path/nessie` (404 when absent); creation is `POST /api/v3/catalog` with `entityType: source`.
- The Nessie config keys come from `GET /api/v3/source/type/NESSIE`: `nessieEndpoint`, `nessieAuthType: NONE`, `storageProvider: AWS`, `awsRootPath: warehouse`, `credentialType: ACCESS_KEY`, `awsAccessKey`, `awsAccessSecret`, `secure: false`, `propertyList`. It is `awsRootPath`, **not** `rootPath`.
- Verified end to end on clean volumes: bootstrap -> ingestion -> `SELECT COUNT(*) FROM nessie.lakehouse.churn_features` returned **2,500** through the auto-created source.

Still manual afterwards: one `Run All` click for MLflow, Tableau's Dremio password prompt, and the one-time Tableau driver copy. On Windows the Dremio and MinIO UI logins are automated by `setup/dremio_autologin.ps1`; on macOS/Linux there is no launcher, so they stay manual. Tableau cannot be automated: its password is tied to the local user's saved credentials.

### Vault (service to service, built 2026-11-27)

The teacher also raised service-to-service identity and HashiCorp Vault. What exists now, and what deliberately does not:

**Built:** `hashicorp/vault:2.2.2` in **dev mode** (in-memory, unsealed, root token `lakehouse-dev-root` from `VAULT_DEV_ROOT_TOKEN_ID`) plus three kinds of one-shot:

| Service | Image | Does |
|---|---|---|
| `vault-init` | vault | The only container holding the root token. Keeps the admin pair at `secret/lakehouse/minio`, then per consumer writes a key at `secret/lakehouse/s3/<svc>`, a policy that can read only that path, an AppRole with `token_ttl=1h`, and `role_id`/`secret_id` into `approle-<svc>`. Also writes the key to the `s3seed` volume for provisioning. |
| `minio-provision` | minio (ships `mc`) | Registers the same pair as a bucket-scoped MinIO user: `nessie-svc` and `mlflow-svc` read/write their own bucket, `dremio-svc` is **read-only** on `warehouse`, under canned policies `lakehouse-warehouse-rw`, `lakehouse-mlflow-rw`, `lakehouse-warehouse-ro`. |
| `nessie-creds`, `mlflow-creds`, `dremio-creds` | vault | Log in with their own AppRole and render only their own key into `s3-creds-<svc>`. |

- `depends_on` orders it: `vault` healthy -> `vault-init` -> `minio-provision` (after `minio-init` created the buckets) -> `*-creds` -> `nessie`/`mlflow`. `minio-init` uses the `.env` bootstrap pair, as `minio` itself does.
- Dev mode is in-memory, so `docker compose restart vault` empties it. `vault-init` restores each key from the `s3seed` volume rather than regenerating it, which keeps MinIO's users and the running consumers valid; that path is exercised by restarting Vault and running `up` again. Keys only rotate if `s3seed` is deleted, and then the consumers must be recreated (`docker compose up -d --force-recreate nessie mlflow`).
- Keys are reused while Vault still holds them (`vault kv get` first), so a second `up` on a running stack does not rotate a key out from under a serving consumer. A Vault restart wipes the store and issues new keys; `mc admin user add` updates the secret of the existing user, so MinIO keeps exactly one identity per service instead of accumulating users.
- The `s3seed` volume is read only by `minio-provision`; no application reads it. Consumers read from Vault through their own AppRole.
- Nessie gets its dotted Quarkus properties through `env "nessie.catalog.secrets.access-key.name=..."` — dash rejects `export` with dots in the name, so `env` is required.
- MLflow uses the `sh -c '...; exec "$@"' <name>` trick so its pinned `command:` list is unchanged. In compose, shell variables must be written `$$VAR` or Compose interpolates them first.
- `vault-init`, `minio-provision` and the sidecars run as `user: "0:0"`; the named volumes are root-owned and those images are unprivileged.
- Tool notes: `vault token lookup` has no `-field` flag (use `vault read -field=policies auth/token/lookup-self`); `mc admin user remove` takes no `--force`; and a KV v2 policy path must be written relative to the mount (`secret/data/<path>`), because `secret/data/secret/...` fails closed. That last mistake originally rendered *empty* keys while the sidecar still exited 0, so `vault_fetch.sh` now aborts on an empty read.
- Verified 2026-11-27 after a full `down`/`up`: `vault-init`, `minio-init`, `minio-provision`, `nessie-creds`, `mlflow-creds` all exit 0; a second `up` logs `reusing the existing key` and leaves the rendered files unchanged; after `docker compose restart vault` plus an `up` the log says `restored the <svc> key from s3seed`, the rendered keys are byte-identical and an MLflow S3 write still succeeds; `mc admin user list` shows exactly `nessie-svc` and `mlflow-svc`; each key lists only its own bucket and gets `AccessDenied` on the other; as the nessie role its own KV path reads while another service's path, a write and `vault policy list` all return 403; `spark-sql` counts **2,500** rows, Dremio's SQL returns 2,500, MLflow round-trips an object, and Nessie main stays at `640214d2...` matching `state/ingest_summary.json`.

**Dremio is a consumer too (added 2026-12-03).** Its Nessie source used to be configured with the MinIO root pair, which made the admin credential the one identity still serving a workload. It now has its own AppRole, its own key at `secret/lakehouse/s3/dremio`, and its own MinIO user `dremio-svc` that is **read-only on `warehouse`** - Dremio only reads those tables; Spark is what commits them. `setup/dremio_bootstrap.ps1` asks the `dremio-creds` sidecar for the key (`docker compose run --rm --no-deps --entrypoint sh dremio-creds -c '/vault-fetch.sh >/dev/null && cat /credentials/s3.env'`) instead of reading `.env`, and recreates an existing source whose `awsAccessKey` no longer matches. Tableau never talks to MinIO: it goes through Dremio. The root pair is now used only by `minio`/`minio-init` and as the last-resort fallback in that script.

**Deliberately not done:** token renewal/rotation/revocation, dynamic secrets, mTLS, and delivery of `role_id`/`secret_id` by an orchestrator instead of a volume. Dev mode keeps secrets in memory, so every restart re-issues them.

### Temporary credentials (the other half of service-to-service, built 2026-12-03)

Identity and permission were in place; what was missing is that a credential
should be temporary. `setup/temp_creds_demo.sh` demonstrates it on a live stack:

```bash
docker compose run --rm --no-deps --entrypoint sh minio-provision /temp-creds-demo.sh
```

- It reads the `nessie` identity from the `s3seed` volume, issues a MinIO service
  account for that user with an expiry 20 minutes out (`TTL="30 minutes"`
  overrides it), lists `warehouse` with the temporary key, is refused on
  `mlflow`, then revokes it.
- MinIO refuses any expiry under 15 minutes and rounds the value down, so an
  exact `15m` fails with `invalid service account expiration`. Leave headroom.
- The temporary credential inherits the parent user's canned policy, so the
  bucket split still holds; the root pair is used only to issue and revoke.
- The `compose` file mounts the script into `minio-provision` for that reason;
  it is not part of the normal `up`. `Show STS.bat` wraps it for a room demo.
- `vault_fetch.sh` now prints the AppRole token lease (`token lease 3600s,
  renewable`) so the login itself is visibly temporary.

Still manual: rotating a live service's S3 key. Delete `secret/lakehouse/s3/<svc>`
and its file in `s3seed`, `docker compose up -d`, then recreate the consumers.
Nothing auto-rotates, and this is not done during a demo.

## Verification and change discipline

Verification means running the demo, not just reading files.

Before claiming a change works:

1. `docker compose config` passes.
2. Core endpoints return 200.
3. Nessie main matches `state/ingest_summary.json` after ingestion.
3b. `vault-init`, `minio-provision` and all three `*-creds` sidecars exit 0; each service's AppRole reads only its own path and is denied a write; each MinIO user reaches only its own bucket; a Spark/MLflow S3 read succeeds with the rendered keys; `setup/temp_creds_demo.sh` issues a credential with an expiry, reaches only its own bucket, and is refused on the other.
3c. `Start Demo.bat` prints `Dremio signed in.` and `MinIO signed in.`; if the demo browser is blocked it still opens the normal login tabs instead of aborting the start.
4. Dremio returns the expected 2,500 rows.
5. MLflow has the expected runs, models, and champion alias.
6. Tableau workbook opens against Dremio.
7. Docs, deck notes, `Presentation_Script.md`, `START HERE.md`, and README remain consistent.
8. A second start does not duplicate the Dremio user or the Nessie source, and a reset recreates exactly one admin (verified 2026-11-23).

Any V2 behavior change must update the synced artifacts: V2 README, `START HERE.md`, deck speaker notes, `Presentation_Script.md`, and this AGENTS.md when instructions change. V1 and the original paper presentation remain frozen.

Do not claim a fresh 16 GB machine or a clean-machine end-to-end run is verified; only the 8 GB laptop path has been tested. Do not claim the demo is one-click from zero: notebook **Run All**, the Tableau driver copy and Tableau's password prompt are still manual.

## Contributing with AI agents

Everyone here works through an AI agent, so these rules are written for the agent to follow:

- Run `git pull --ff-only` before editing. If a push is rejected, pull and rebase/merge; **never force-push `main`**. The single exception was the user-approved 2026-12-05 history rewrite; do not treat it as precedent.
- Pushing to `main` runs `.github/workflows/telegram-commit.yml`, which posts the commit body to the team's Telegram group (needs the `TELEGRAM_BOT_TOKEN` and `TELEGRAM_CHAT_ID` secrets). To test the bot, dispatch `.github/workflows/telegram-send.yml` with a `message` input - never a throwaway commit.
- **No AI attribution in commit messages.** No `Co-Authored-By` trailer, no "Generated with ..." line, no emoji signature. Every commit body is quoted into the team's Telegram group, so a tool signature is noise the whole class reads. Write the message as the author would.
- These files implement auto-provisioning and must not be deleted, reverted, or "cleaned up": `setup/dremio_bootstrap.ps1`, `setup/dremio_autologin.ps1`, `setup/vault_init.sh`, `setup/vault_fetch.sh`, `setup/minio_provision.sh`, `setup/temp_creds_demo.sh`, `Show STS.bat`, the `[3b/5]`, `[3c/5]` and `[3d/5]` calls in `Start Demo.bat`, and the `vault*` / `*-creds` services in `docker-compose.yml`.
- A stale local copy can make these look absent. Verify against the remote before rewriting anything: `git show origin/main:setup/dremio_bootstrap.ps1`.
- If a task seems to require removing them, stop and ask — that would regress the teacher-requested autologin and the Vault work.
- After pushing, confirm they survived: `git log --oneline -- setup/ "Start Demo.bat"`.

## Current state

- Presentation: recorded and done.
- Working directory: session moved to `C:\Theara\YEAR 3\SEMESTER 1\PP`; repo at `Data Lakehouse\MLflow Exact Stack V2`.
- Local repo: `main` tracks `origin/main` (43 tracked files); all earlier branches and PRs are merged or closed, so only `main` remains. `.env` and local session summaries stay untracked; `derby.log` and `metastore_db/` are disposable Spark leftovers.
- History: rewritten once on 2026-12-05 to fix commit authors and strip Codebuff trailers; every commit now belongs to `ThearaGithub` or `Khannudomvirak`. Old commits referenced in PR pages still exist under `refs/pull/*` — that is server-side and permanent. A clone showing the old authors or Codebuff text is simply stale: `git fetch origin && git reset --hard origin/main`.
- Repo: public.
- Stack: **not running** as of 2026-12-05 (`docker info` cannot reach Docker Desktop). The last full run was 2026-12-03 with all twelve services up and the one-shots exited 0; that day `vault` was restarted on purpose to exercise the in-memory wipe and re-seeded all three keys.
- ZIP: not present; the public repo is the complete clone source.
- Autologin: Dremio provisioning **implemented and verified** 2026-11-23 (admin123 user, Nessie source, `.env` password, launcher step `[3b/5]`). Browser sign-in for Dremio and MinIO **added** 2026-12-03 via `setup/dremio_autologin.ps1` (`[3c/5]`, `[3d/5]`); its fill/submit logic is tested headlessly against a dummy form, but **has never been run against the real Dremio or MinIO login page** - do not claim it works until it prints both `signed in.` lines. Notebook auto-run and the landing page were rejected.
- Vault: dev-mode container with **one identity per service** (policy + AppRole + fetch sidecar) and **one bucket-scoped MinIO user per service** **implemented and verified** 2026-11-27, with Dremio's own read-only identity added 2026-12-03 (see "Vault" above). Temporary credentials are shown too: `setup/temp_creds_demo.sh` / `Show STS.bat` issue a 20-minute credential for the `nessie` identity and prove it is still bucket-scoped, and the sidecars print their AppRole token lease. MinIO's own root login is still the Compose default pair (`minioadmin`/`minioadmin`, overridable in `.env`); automatic rotation and revocation stay the production story.
- Stack state after the service-to-service work: all twelve compose services settled, MinIO holds exactly three non-root users (`nessie-svc` rw on `warehouse`, `mlflow-svc` rw on `mlflow`, `dremio-svc` **ro** on `warehouse`). MLflow was rebuilt by hand after the reset (Dremio stopped first, since 8 GB cannot hold both): 2 runs, `rf-100` (ROC AUC 0.7995) and `rf-300` (0.785), `churn_classifier` at versions 1-2 with `@champion` on version 1 (run `833500d8...`, the `rf-100` model). Eleven Docker volumes are declared: `minio-data`, `nessie-data`, `mlflow-data`, `dremio-data`, `s3seed`, and three `approle-*` plus three `s3-creds-*`; `Reset Demo.bat` / `down -v` clears all of them. An audit removed one stale `lakehouse-exact_vault-creds` volume left over from the earlier shared-file design.
