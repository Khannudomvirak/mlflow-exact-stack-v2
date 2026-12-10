# MLflow Exact Stack V2 — Presentation Script

This is the readable version of the speaker notes in `MLflow_Exact_Stack_V2_Presentation.pptx`.

Use **Presenter View** (`Alt+F5`) during the presentation: the audience sees the slides, and you see these notes. This file is for reading, printing, or practising.

## Speaker order

Using the group order on slide 1:

| # | Speaker | Slides | Section | Target time |
|---|---|---|---|---|
| 1 | Khon Sotheara | 1–2 | Opening + architecture | 1:15 |
| 2 | Khann Udomvirak | 3–5 | Six pieces, running proof, the new four tools | 2:20 |
| 3 | Chea Sela | 6–7 | The MLflow layer + security | 1:45 |
| 4 | Theng Sivchheng | 8–9 | Demo + Q&A lead | 1:15 |

Total: about 6:35 with the security and new-tools slides. All four can join the Q&A; Theng leads the close.

## Before you present

- Start the stack with `Modern Demo.bat`.
- If you reset first, click **Run All** once in the notebook so MLflow has the two runs and the `v1` champion.
- Superset seeds itself on start; there is no user or source to create by hand.
- Put the deck in Presenter View, not Slideshow mode, if you want the notes on your screen.

## Slide 1 — Opening: Where MLflow fits — Khon Sotheara

Open with his question: where does MLflow fit, and how would you build it.

This version does not approximate anything — every box in his drawing is the real open-source component, running in Docker on this laptop.

The run: the completed picture, the six pieces, what is actually running, the four new tools he asked for, the MLflow bridge, the demo, then the questions we expect. Everything shown is live, not a mock-up.

## Slide 2 — Architecture: The architecture, made real — Khon Sotheara

Walk left to right.

Sources are two CSV batches; a Spark ingestion job lands them in MinIO as Parquet, under Iceberg tables, versioned by the Nessie catalog.

From that lake two engines read the same tables: Trino for the BI branch on top, Spark for ML at the bottom, feeding Jupyter. MLflow is the violet layer that records what each model learned.

Green outline means running and verified today, all boxes including the Superset dashboard. Say clearly: MinIO is the S3 API, so this is the same architecture, not a toy.

Superset is the dashboard tool: it runs in the browser on port 8088 and reads Trino. Next to it, Airflow writes the hourly marts into Postgres and Streamlit answers ad-hoc questions on the same tables.

One thing his drawing does not show is Vault. Every credential in the stack is issued per service: Nessie, MLflow and Trino each authenticate to Vault as themselves and receive only their own key. One sentence here; the detail belongs in the Q&A.

**Handoff:** Khann Udomvirak takes slides 3–5.

## Slide 3 — Recipe: Six pieces, assembled bottom-up — Khann Udomvirak

Six pieces, bottom-up. You do not buy a lakehouse; you assemble it:

- storage
- table format
- catalog
- ingestion
- compute
- ML lifecycle

Name the versions: Spark 3.5.9, Iceberg 1.11, Nessie 0.109, MLflow 3.17.2, Trino 479, Superset 4.1.2, Airflow 3.

The role of each:

- MinIO gives the S3 API.
- Iceberg gives ACID tables on files.
- Nessie gives Git-style commits to the whole warehouse.
- Spark and Trino read the same data.
- MLflow is the governance layer.

In production you swap MinIO for S3 and local Spark for managed Spark without touching the notebook.

He drew six boxes and no security box, so name the seventh piece out loud: Vault. It is not in the diagram because it stores no data — it stores credentials, and each service gets its own.

## Slide 4 — Proof: What is actually running — Khann Udomvirak

This is the honest hardware slide.

On an 8 GB laptop the whole stack uses about 3.8 GB of containers; MLflow is the biggest at 1.4 GB, Trino and Airflow are next at 0.76 and 0.73 GB, and Vault — the newest piece — is the smallest at 0.28 GB.

The modern profile is seventeen compose services: the long-running containers plus the one-shot init and sidecar jobs. The init and sidecar containers exit once they have done their job, so they cost nothing at rest.

The trick was capping the WSL VM at 6 GB: the default ~3.9 GB was too small, and a large image pull at 7.4 GiB froze the host.

The 3.8 GB figure is containers only, measured on 2026-12-10 with every UI up and 2.6 GB free on the host.

Every box is live: Trino returns 2,500 rows from the Iceberg table, Superset serves the four charts, Airflow loads the three marts, Streamlit answers from the same Trino connection.

Rule for the demo: stop MLflow when the machine gets tight; it is the single heaviest container and the BI path does not need it.

## Slide 5 — The new four: What the four tools actually do — Khann Udomvirak

This is his latest request, answered on one slide.

Trino takes the SQL seat Dremio had. It reads Iceberg through Nessie on port 8080, and its MinIO user is read-only, so nothing in the BI path can change the lake. It also joins Postgres in the same query, which is what makes the marts useful.

Superset is the dashboard: four charts on 8088, seeded by a bootstrap script, so there is nothing to build on stage. Churn by contract, by tenure group, by internet service, plus the mart version Airflow writes.

Airflow is the schedule: an hourly DAG pulls those three aggregates out of Trino with SQL and loads them into Postgres, so the dashboard reads a small table instead of recomputing.

Streamlit is the question box on 8501, for one-off questions that do not deserve a chart.

The line to land: all four read the same Nessie commit Spark wrote, so the dashboard and the model cannot disagree about the data.

**Handoff:** Chea Sela takes slides 6–7.

## Slide 6 — The MLflow layer: From data version to model version — Chea Sela

This is the slide that answers where MLflow fits.

The lakehouse side has two Nessie commits: 2,000 rows that we train on, 2,500 rows that represent current data. The table name can carry a commit hash, so we train on the exact historical version.

The exact hashes change on a fresh run, so the slide shows hash slots; read the live values from the notebook.

Each run logs `training_nessie_commit`, the row count, and the metrics. The better model, `rf-100` with ROC AUC 0.799 against 0.785, becomes version 1 of `churn_classifier`, and the `champion` alias points at it. A serving job loads `models:/churn_classifier@champion`.

If he asks why not a snapshot id: Nessie exposes only the snapshot for the current commit; the commit hash is the Git-like handle.

## Slide 7 — Security: Who is allowed to read what — Chea Sela

This answers his second question: where do credentials come from, and what does service to service actually mean.

The three cards, left to right:

- **One identity per service.** Vault is the only secret store. Nessie, MLflow and Trino each log in with their own AppRole and a one-hour token; the root token exists only in the init container, which exits.
- **Read only its own secret.** Each policy allows `read` on one path - `secret/lakehouse/s3/nessie`, `.../mlflow` or `.../trino`. A denied read aborts the sidecar instead of rendering an empty key.
- **Its own bucket, its own user.** MinIO gets `nessie-svc` and `mlflow-svc` limited to their own bucket, and `trino-svc` which can only read `warehouse`.

Verified on the running stack: each role reads its own path and is denied a write; each key lists only its own bucket and is refused on the other. Trino reads the 2,500-row table through its own read-only key, and the same key is refused a write - which is the point: the reader cannot alter the lake.

The second half of service to service is that a credential is never permanent. A service gets one with an expiry and it dies on its own - one command shows it: the nessie identity is exchanged for a credential that expires in 20 minutes, still lists `warehouse`, is refused on `mlflow`, and is revoked.

The honest part: this is dev mode on a laptop, the MinIO admin pair is still a bootstrap value from `.env`, nothing rotates automatically, and production adds rotation, revocation and service-to-service TLS.

**Handoff:** Theng Sivchheng takes slides 8–9.

## Slide 8 — Demo: Four minutes, four stops — Theng Sivchheng

Demo script.

Double-click `Modern Demo.bat`: it starts Docker Desktop if needed, brings up the stack, waits for health, makes sure the two data versions are loaded, seeds the Superset dashboard, and opens the UIs. It does not open the deck - double-click it and press `Alt+F5`.

If you reset first, MLflow starts empty: open Jupyter and **Run All** once to recreate the two runs and the `v1` champion; the saved outputs are refreshed.

If the stack was preserved, the two runs are already loaded, so just open Jupyter to show them and do **not** Run All.

In MLflow: experiment `churn-lakehouse-exact-stack`, open a run. **Parameters** shows `training_nessie_commit`; **Metrics** compares ROC AUC; **Models** shows `churn_classifier` and the `champion` alias.

At about 3:30 open Superset on port 8088 (`admin` / `admin`) and show **Churn Dashboard (Trino)**: churn by contract, tenure, and internet, all queried live from the same Iceberg table.

Then show the federated query in one statement:

```sql
SELECT * FROM postgresql.public.mart_churn_by_contract;
```

That is Trino reading the Airflow-written Postgres marts in the same session as the lake. The first build takes several minutes; later runs are cached.

The stack provisions its own identities on start: Vault issues each service a role, and MinIO gets a matching bucket-scoped user. There is nothing extra to click.

## Slide 9 — Q&A: Questions we expect — Theng Sivchheng, then all four

Close with the three likely questions and the one-liner: MLflow does not replace the lakehouse; it makes the lakehouse auditable. Question 2 on the slide is deliberately short: identity got its own slide, so the detail is on slide 6 and this card only names it.

If he asks about the dashboard box, say it is delivered: Superset runs in the browser on 8088, four charts seeded automatically, all served by Trino from the same Iceberg table.

If he asks about **Vault**, the deck already covers it on slide 6; if the stack is still up and he wants proof, open <http://localhost:8200> and sign in with the token `lakehouse-dev-root`. Auth Methods -> approle lists one role per service; `lakehouse-s3-nessie`, `lakehouse-s3-mlflow` and `lakehouse-s3-trino` are three read-only policies pointing at three separate secret paths. Nessie, MLflow and Trino each log in as themselves and read only their own key. The storage side matches: in MinIO's console the users are `nessie-svc`, restricted to the `warehouse` bucket, `mlflow-svc`, restricted to `mlflow`, and `trino-svc`, read-only on `warehouse` - none can touch another's bucket or write where it should not. If he asks whether the credential is temporary, run `docker compose run --rm --no-deps --entrypoint sh minio-provision /temp-creds-demo.sh`: it issues a credential that expires in 20 minutes and shows that it is still refused on the other bucket. Then say the honest part: this is dev mode on a laptop, the MinIO admin pair is still a bootstrap value, nothing rotates automatically, and rotation, revocation and service-to-service TLS are the production story.

If he asks about scale, the same compose file is the recipe; managed services replace the local ones one by one, and the notebook proves the code does not change.

If he asks, **“What are you actually building?”** say:

> We are building a versioned storage system. The churn data is only the test load: it lets us prove that the same table can serve a dashboard and train a model, and that MLflow can trace the model back to the exact data version.

If he asks whether the data is real: no, it is deterministic synthetic data. The point is the system and the traceability, not churn-prediction accuracy.

## One-line close

> MLflow does not replace the lakehouse — it makes every model traceable to its data.
