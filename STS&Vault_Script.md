# STS & Vault — Speaker Script

**Deck:** `STS&Vault.pptx` — 9 slides
**Topic:** service-to-service identity in the lakehouse, and the temporary credential
**Total target:** 5:00 (plus Q&A)

This is the deck for the second half of the service-to-service story. The Vault week
covered *who* a service is. This one adds *how long* that identity may act, using the
MinIO service-account demo behind `Show STS.bat`.

Everything below is spoken text. Anything in *italics* is a stage direction, not a line.

---

## Speaker plan

| Speaker | Slides | Section | Target | Cumulative |
|---|---|---|---|---|
| Khon Sotheara | 1–2 | Title + the model | 1:00 | 1:00 |
| Khann Udomvirak | 3–4 | Vault side + the temporary credential | 1:35 | 2:35 |
| Chea Sela | 5–6 | Scope + the proof | 1:00 | 3:35 |
| Theng Sivchheng | 7–9 | Limits, run it, close | 1:25 | 5:00 |

All four stay for Q&A. Sivchheng leads and takes the last question.

Rules for the room:

- Keep the two systems separate. Vault answers identity; MinIO answers lifetime. Do not
  describe them as one product.
- Never call the demo "AWS STS". It is a MinIO service account issued with `--expiry`.
  Slide 7 says so; say it before someone asks.
- If you are behind on time, cut slide 8's second command, not slide 6. The refusals are
  the point.

---

## Slide 1 — Title: "STS & Vault" (Sotheara)

*On screen: the title, the one-line promise, the six tags (Vault · AppRole · Policy ·
Service account · Expiry · Revoke).*
*Time: 0:20.*

> This is the short deck for the other half of last week's question. Vault told us **who**
> a service is: its own AppRole, its own policy, its own key. That solved identification.
>
> It did not solve lifetime. A key that sits in a file is still a key that sits in a file
> forever. So today's deck is about the second half — a credential that is handed out,
> used, and then stops working.
>
> The title is the whole idea: **STS and Vault.** Vault is the identity. The temporary
> credential is the deadline.

*Cue:* "Let me start by separating the two questions."

---

## Slide 2 — 01 · The model: "Identity is not a password" (Sotheara)

*On screen: two cards — WHO ARE YOU? (Vault) and HOW LONG MAY YOU ACT? (MinIO service
account) — and the banner "A key in a file is both answers at once — and neither answer
ever expires."*
*Time: 0:40.*

> There are two questions hiding inside "service-to-service authentication", and they have
> different answers.
>
> The first is **who are you**. In this stack that is Vault. A container logs in with its
> own AppRole, gets a one-hour token with a read-only policy, and that policy opens exactly
> one path — its own secret. No consumer holds the root token, and no two consumers share
> a key. That was last week's work.
>
> The second is **how long may you act**. That is not a policy question, it is a clock
> question. MinIO hands the service a credential with an expiry. The credential inherits
> the parent's permissions, so it is not more powerful for being shorter — it is just
> mortal.
>
> Put the two together and the old design looks exactly as bad as it was: one key in one
> file gave both answers, and neither answer had an end date.

*Cue:* "Here is the Vault half, quickly, because the new part builds on it."

---

## Slide 3 — 02 · The Vault side: "The service logs in as itself" (Udomvirak)

*On screen: four numbered steps — identity per service, role_id and secret_id, the sidecar
logs in, one path read only — plus the mounted `/credentials/s3.env` card.*
*Time: 0:45.*

> Read the four steps in the order Compose runs them.
>
> **One.** `vault-init` writes a policy and an AppRole for each of the three consumers —
> Nessie, MLflow and Dremio. The token lives one hour, with a four-hour maximum.
>
> **Two.** That role's `role_id` and `secret_id` are dropped into that service's own
> approle volume. Nothing else mounts it.
>
> **Three.** A one-shot sidecar per service — `nessie-creds`, `mlflow-creds`,
> `dremio-creds` — calls the AppRole login and prints the lease it received. That print is
> the visible proof that the identity itself is temporary.
>
> **Four.** The policy opens one path: `secret/lakehouse/s3/<service>`. A foreign path or a
> write comes back 403.
>
> What the consumer mounts is just two lines in `/credentials/s3.env`, rendered at start.
> And the guard matters: the fetch script aborts on an empty read, so a denied path can
> never quietly render a blank key.

*Cue:* "That is identity. Now the part this deck is named after."

---

## Slide 4 — 03 · The temporary credential: "And then the key gets a deadline" (Udomvirak)

*On screen: five numbered rows from `setup/temp_creds_demo.sh` — prove, ask, use, refused,
revoke.*
*Time: 0:50.*

> This is the live demo, and it is five lines long.
>
> **One.** The script picks up the same key Vault handed Nessie, and lists the one bucket
> that key can see: `warehouse`.
>
> **Two.** It asks MinIO for a service account with an expiry — 20 minutes from now. MinIO
> returns a new access key and its expiration timestamp. The parent's secret is never
> printed.
>
> **Three.** That temporary key lists `warehouse`, because permissions are inherited.
>
> **Four.** It tries `mlflow` — the other service's bucket — and gets **AccessDenied**. A
> shorter life did not widen the permissions.
>
> **Five.** The script revokes the key. It would have died on its own, but leaving it is
> sloppy, so it goes now. The root account was used only to issue and revoke; it never
> touches the data.
>
> The whole run is read-only towards the lakehouse. It lists; it never writes, deletes or
> re-ingests.

*Cue:* "So what exactly can each identity reach? A table makes it obvious."

---

## Slide 5 — 04 · The scope: "What each identity can reach" (Sela)

*On screen: the five-row table — nessie-svc, mlflow-svc, dremio-svc, temporary svcacct,
root admin — with bucket, rights and lifetime.*
*Time: 0:30.*

> Read it down the columns, because the same split exists twice: Vault decides which secret
> you may read, MinIO decides which bucket you may touch.
>
> `nessie-svc` writes `warehouse`. `mlflow-svc` writes `mlflow`. `dremio-svc` reads
> `warehouse` and only reads it — Spark is what commits tables, Dremio only queries them,
> so a read-only user is the honest permission.
>
> The temporary credential is the fourth row: it inherits the `nessie-svc` permissions and
> carries a 20-minute clock. Same reach, shorter life.
>
> The last row is the honest exception. The root admin pair still exists, it still comes
> from `.env`, and it is used to issue and revoke — and by the MinIO server itself at
> boot. No application reads it.

*Cue:* "And the run does not just claim that. It shows it."

---

## Slide 6 — 05 · The proof: "What the run actually showed" (Sela)

*On screen: 20 min · 1 bucket · AccessDenied · 0 rows changed, then the eight checks and
the line "Identity, then expiry, then a refusal — in that order, on screen."*
*Time: 0:30.*

> Four numbers, and one of them is zero on purpose.
>
> Twenty minutes is the lifetime, and 15 is MinIO's floor — anything under that is refused,
> which is why the demo asks for 20 and not 15.
>
> One bucket is all the temporary key can reach. The neighbour's bucket answers
> AccessDenied. And zero rows changed, because the demo only lists.
>
> The checks underneath are the actual order of events: sign in as itself, receive an
> expiry, list the warehouse, get refused on `mlflow`, then revoke. If any step fails, the
> script exits non-zero and `Show STS.bat` stops with a message instead of pretending it
> worked.
>
> That last point is a design rule in this repo: a demo that fails quietly is worse than no
> demo.

*Cue:* "Now the part that keeps us honest."

---

## Slide 7 — 06 · The honest part: "What this does not do" (Sivchheng)

*On screen: six limit cards — dev-mode Vault, nothing rotates, 15-minute floor, not AWS
STS, one bootstrap secret, desktop only.*
*Time: 0:40.*

> Six limits, and I would rather say them than be caught by them.
>
> **Dev-mode Vault** is in memory and unsealed. A restart empties it; `vault-init` restores
> each key from the `s3seed` volume instead of rotating it, so the running consumers stay
> valid.
>
> **Nothing rotates.** Keys live until someone deletes the KV path and the seed file, then
> recreates the consumers. That is a manual sequence, not a schedule.
>
> **The 15-minute floor** is MinIO's, not ours: it refuses an expiry under 15 minutes and
> rounds down, so 20 is the margin.
>
> **It is not AWS STS.** This is a MinIO service account issued with `mc admin user
> svcacct add --expiry`. No `AssumeRole`, no federation, no cloud identity provider. The
> shape is the same; the machinery is MinIO's.
>
> **One bootstrap secret** remains: MinIO's root pair, because it has to exist before Vault
> can store anything. No service reads it.
>
> **And it is desktop-only:** plain HTTP inside the Compose network, no mTLS, dev mode. Keep
> every port local.
>
> Production would add renewal, revocation on demand, real rotation and TLS. None of that is
> claimed here.

*Cue:* "Which leaves how to see it yourself."

---

## Slide 8 — 07 · Run it: "One command, or one double-click" (Sivchheng)

*On screen: the `Show STS.bat` card with the Compose command and the `-e TTL` form, the
five expected output lines, and the failure banner.*
*Time: 0:25.*

> On Windows, double-click **`Show STS.bat`**. It checks Docker and MinIO first, then runs
> the script in the pinned MinIO image — so there is no new image and nothing to install.
>
> From any Docker host, it is the Compose command on the left. And if you want a different
> lifetime, pass it into the container with `-e TTL="30 minutes"` — the override has to go
> through `docker compose run`, not the `.bat` file.
>
> You should see five things: the identity's buckets, a temporary key with an expiry, the
> same listing through that key, AccessDenied on `mlflow`, and finally the line *issued,
> scoped, denied elsewhere, revoked*. If that last line is missing, the demo failed — and
> it will have said so.

*Cue:* "One sentence to close."

---

## Slide 9 — 08 · One sentence (Sivchheng)

*On screen: the sentence in large type, the three cards (question / build / proof), the
repo line and the four names.*
*Time: 0:20, then Q&A.*

> **Vault answers who the service is; MinIO answers how long it may act — and neither
> answer is a password in a file.**
>
> That is the two halves in one line. The lakehouse and MLflow story has not changed: the
> same table still serves the dashboard and trains the model, and MLflow still records the
> exact Nessie commit behind each run. What changed is that the credentials on the way there
> are now owned by one service each, and one of them has a deadline.
>
> Thank you. Questions?

---

## Q&A — short answers

Keep these to two sentences. If the question needs more, it is a follow-up conversation.

**"So is this AWS STS?"**
No. It is a MinIO service account created with `mc admin user svcacct add --expiry`, and its
permissions are inherited from the parent user. Same idea as STS — short-lived, scoped,
revocable — but the mechanism is MinIO's, not `AssumeRole`.

**"Why 20 minutes and not 15?"**
Because MinIO refuses any expiry under 15 minutes and rounds down, so an exact 15 can be
rejected once a second has passed. Twenty leaves a margin and still fits in a demo.

**"What stops the temporary key from reading the other bucket?"**
The same policy the parent user already had. A service account cannot exceed its parent, so
the temp key reaches `warehouse` and nothing else; `mlflow` returns AccessDenied.

**"What happens when the 20 minutes run out?"**
MinIO stops accepting the key. The demo also revokes it explicitly, so nothing is left
behind either way.

**"Why have Vault at all if MinIO enforces the bucket?"**
Because they enforce different things. Vault decides who may read which secret and gives
each service a lease; MinIO decides which bucket that identity may touch. Two independent
enforcement points is the point.

**"Is the root account still around?"**
Yes, and we say so on slide 7. It comes from `.env` because the MinIO server needs it to
start; it is used to issue and revoke the temporary credential, and no application reads it.

**"Does the lakehouse demo still work the same?"**
Yes. Same 2,500 rows, same Nessie `main`, same dashboard and model. The credential path
changed; the data path did not.

**"Can you run it now?"**
Yes — `Show STS.bat` on Windows, or the Compose command on slide 8. It takes about twenty
seconds and it is read-only.

**"Where is the code?"**
`github.com/ThearaGithub/mlflow-exact-stack-v2` — the deck and this script are on `main`
(merged 2026-12-05); the demo itself is `Show STS.bat` plus `setup/temp_creds_demo.sh`,
which have been on `main` since the Vault week.

---

## Prep checklist

1. Stack up and MinIO healthy: `docker compose ps` shows `minio` running.
2. Run `Show STS.bat` once before the talk, so the 20-second output is familiar.
3. Confirm the deck opens on the presenting machine — Segoe UI and Consolas are the fonts.
4. Keep `README.md` open at the "service-to-service" section for a live reference.
5. Do not leave the issued credential lying around: the script revokes it, and the list
   command in the `.bat` is only for showing that it existed.
6. Say the numbers out loud once. If the script changes, change the slide, not the sentence.
