# Deployment

The demo runs for free on Hugging Face and Neon:

| Piece | Where | What |
|---|---|---|
| App | Public [Gradio Space](https://huggingface.co/docs/hub/spaces-sdk-gradio) on ZeroGPU hardware (free) | `app.py`, `space.json`, `requirements.txt`, `README.md`: no project code |
| Code | Private Hugging Face model repository `<user>/liversira-bundle` | The API, LiverSira-AI with the image model's checkpoints, and the built web app |
| Database | [Neon](https://neon.com/docs/introduction/free-plan) PostgreSQL (free) | Users and cases, with their images |

Hugging Face keeps Docker Spaces for paid plans, so the Space uses the Gradio SDK only as a machine
to run on: at start, `deploy/huggingface/app.py` downloads the bundle at the exact revision of the
deploy, runs the database migrations and starts the API, which also serves the web app, on port 7860.
The models run on the CPU; no GPU time is used. The code stays private: the Space's own files are
public, but they contain no project code.

After CI passes on `main`, the `deploy` workflow builds the web app, uploads the bundle and then the
Space's files (`deploy/huggingface/make_space.py`), and the Space restarts with them.

Free Spaces sleep after a while without visitors and take a minute or two to wake up: open the link
a few minutes before a presentation. A Space's disk is wiped on every restart, which is why the data
lives in Neon. ZeroGPU Spaces on free accounts need a verified e-mail and an account older than 30 days.

## Set up once

1. **Neon.** Create a free account at [neon.com](https://neon.com) and a project (region: Frankfurt).
   Copy the connection string from **Connect**: `postgresql://…@ep-….neon.tech/neondb?sslmode=require`.
2. **Space.** On Hugging Face: **New Space**, name `liversira`, SDK **Gradio** (Blank), hardware
   **ZeroGPU** (free), **Public**. Then **Settings → Variables and secrets → New secret** (not
   *New variable*: variables are public) three times:

   | Secret | Value |
   |---|---|
   | `LIVERSIRA_DATABASE_URL` | the Neon connection string |
   | `LIVERSIRA_JWT_SECRET` | 48 random characters: `python -c "import secrets; print(secrets.token_urlsafe(48))"` |
   | `LIVERSIRA_BUNDLE_TOKEN` | a Hugging Face token of type **Read** (Settings → Access Tokens) |

3. **GitHub.** In this repository: **Settings → Secrets and variables → Actions**:
   - **secret** `HF_TOKEN`: a Hugging Face token of type **Write**
   - **variable** `HF_SPACE`: `<hf-user>/liversira`
4. **Deploy.** **Actions → deploy → Run workflow** (later, merges to `main` deploy by themselves). It
   creates the private `<hf-user>/liversira-bundle` repository the first time. The Space installs its
   requirements (about 5 minutes the first time), then the app is at `https://<hf-user>-liversira.hf.space`.
5. **Check it:** `python deploy/smoke_test.py https://<hf-user>-liversira.hf.space --image scan.png`
   signs up a throwaway user, analyses the image and deletes the case.

## Google sign-in

Optional: without it the apps simply do not show "Continue with Google". The server runs the whole
OAuth flow (authorization code, with a PKCE-style check between the app and the server), so the web
app, the iPhone web app and the Android app all use the same Google client.

1. In the [Google Cloud console](https://console.cloud.google.com/): create (or pick) a project, then
   **APIs & Services → OAuth consent screen**: user type **External**, the app name `LiverSira AI`, your
   e-mail as support and developer contact. Scopes: only the default `openid`, `email` and `profile`
   (no review needed for those). Then **Publish app** (status *In production*): while it is in
   *Testing*, only the test users you list can sign in.
2. **APIs & Services → Credentials → Create credentials → OAuth client ID**, type **Web application**.
   **Authorized redirect URIs**:
   - `https://<hf-user>-liversira.hf.space/api/auth/google/callback`
   - for local work, also `http://localhost:5173/api/auth/google/callback` (Vite) and
     `http://localhost:8000/api/auth/google/callback` (the API alone)

   No *Authorized JavaScript origins* are needed.
3. In the Space, **Settings → Variables and secrets → New secret** twice: `LIVERSIRA_GOOGLE_CLIENT_ID`
   (the client ID, `….apps.googleusercontent.com`) and `LIVERSIRA_GOOGLE_CLIENT_SECRET`. The Space
   restarts; `GET /api/auth/config` then answers `"google": true`.

The Android app comes back through its own link, `liversira://auth`, so it needs no Android client and
no SHA-1 fingerprint. Locally, run the API with the two variables set (`export LIVERSIRA_GOOGLE_CLIENT_ID=…`).

## Report analysis (NLP model files)

Four of the report pipeline's files are gitignored in LiverSira-AI, so they are kept as assets of a
GitHub release of this repository, `nlp-models-v1` (a pre-release, published, not a draft):

| Asset | Path in `ml/` |
|---|---|
| `learned_presence_word_logreg_final.joblib` | `results/nlp/final_test/` |
| `model.safetensors`, `tokenizer.json`, `tokenizer_config.json` | `models/transformers/extraction/clinicalbert/seed42/` |

The deploy workflow downloads them and `make_space.py` adds them to the bundle after checking each
against `results/nlp/phase8/candidates_freeze.json` (the pipeline itself refuses any other copy). The
base ClinicalBERT checkpoint is downloaded from Hugging Face by the Space the first time a report is
analysed. Without the release, the Space runs without report analysis, as in local development.

If the Space fails, its **Logs** tab (Build and Container) shows why. A missing secret is named there.

## Before a presentation

`deploy/seed_demo.py` fills a demo account with the MVP-1 design's test cases and loads the models,
so nothing is slow in front of an audience. It touches only that account, and reads its password from
`LIVERSIRA_DEMO_PASSWORD` or asks for it.

```bash
# once: four SMC-LUD test images the model gets right, named hcc-1, hcc-2, hemangioma-1, hemangioma-2
python deploy/seed_demo.py https://<hf-user>-liversira.hf.space --email <demo e-mail> --create --images demo-images

# 10 minutes before the presentation: wake the Space and load the image model, the report pipeline and
# ClinicalBERT (the Space downloads its base checkpoint again after every restart)
python deploy/seed_demo.py https://<hf-user>-liversira.hf.space --email <demo e-mail> --warm-only
```

It prints each case with the result it expected. `--reset` deletes the account's cases first (it asks).
The report texts are in `deploy/demo/reports/`, with one more for adding a case live
(`live-two-lesions.txt`).

## Run it locally

With Docker, the same code and PostgreSQL:

```bash
git -C ml lfs pull                                     # the image model's checkpoints
echo "LIVERSIRA_JWT_SECRET=$(python -c 'import secrets; print(secrets.token_urlsafe(48))')" > .env
docker compose up --build                              # http://localhost:8000
python deploy/smoke_test.py http://localhost:8000
```

The Space's start-up, without Hugging Face: build the files, then run `app.py` on the local bundle.

```bash
npm --prefix frontend run build
python deploy/huggingface/make_space.py --out build/hf
pip install -r build/hf/space/requirements.txt
LIVERSIRA_BUNDLE_DIR=build/hf/bundle LIVERSIRA_JWT_SECRET=... python build/hf/space/app.py
```

## Other hosts

The Docker image runs anywhere that runs one and gives it about 1 GB of memory. It reads `PORT`
(default 7860), needs `LIVERSIRA_JWT_SECRET`, and uses `LIVERSIRA_DATABASE_URL`; without a database
URL it falls back to SQLite inside the container and says so in the log, so data is lost on restart.
Build it from a checkout whose `ml/` checkpoints are pulled from Git LFS.

## Tracing (optional)

Off by default. To follow a slow request down to its SQL statements and the model call, set on the
Space (or in `docker compose`):

| Variable | Example |
|---|---|
| `LIVERSIRA_TRACING` | `true` |
| `OTEL_EXPORTER_OTLP_ENDPOINT` | the OTLP/HTTP address of any tracing backend you already use (Grafana Cloud, Honeycomb, a Jaeger you run elsewhere) |
| `OTEL_EXPORTER_OTLP_HEADERS` | its API key, as a Space **secret** (`authorization=Bearer ...`) |
| `LIVERSIRA_TRACING_SAMPLE_RATIO` | `0.1` (default: 10% of requests) |

Or `LIVERSIRA_TRACING_EXPORTER=console` to print the spans in the server log, with no backend at all.
The project adds no tracing service of its own.

Each trace has one span per request, named by its route (`POST /api/cases`), one per SQL statement,
and `model.cv.predict` / `model.nlp.analyze` around the model calls. What is sent is filtered in the
server first (`backend/src/liversira_api/tracing.py`, `ALLOWED`): method, route template, status code,
SQL text with `?` placeholders, model kind and outcome. Never the real path (ids), the query string,
the client address, headers, SQL parameters or an error's message.

## Cache (optional)

Off by default: every request computes its answer, as before. The only thing it caches is the admin's
model-monitoring page (`GET /api/admin/monitoring`): aggregates over every model run, the same for
every admin, which take longer to count as cases accumulate. Never a case, an image, a report, a
model result, a consent or anything about one patient or one user.

| Variable | Effect |
|---|---|
| `LIVERSIRA_CACHE=memory` | kept in this process (enough for one instance, such as the Space) |
| `REDIS_URL=redis://host:6379/0` | kept in Redis and shared by every instance (needs `pip install -e "backend[redis]"`; the Docker image has it) |
| `LIVERSIRA_CACHE_TTL_SECONDS` | `60` by default |

A new or deleted case or model run makes the cached numbers stale at once (the next request counts
again); the response-time block is always live. If Redis is set but cannot be reached at start, the
log says so and the app runs with no cache; a Redis error during a request is logged and that request
computes its answer itself. When several requests miss at once, one computes and the others wait for
it (one lock per key, and a short `SET NX PX` lock in Redis).

The model information and the Validation baseline are not in the shared cache on purpose: they are
read once per process from the frozen files the instance itself checked against their manifests, so
sharing them could only let one instance show another's files.

## Static files on a CDN (optional)

The built web app's files in `assets/` carry a hash of their content in their name, so the app sends
them with `Cache-Control: public, max-age=31536000, immutable`; `index.html` is sent with `no-cache`, so
a new release is picked up on the next visit. That already holds without a CDN.

To serve those hashed files from a CDN later, set the CDN's address when building and when running:

```bash
docker build --build-arg ASSET_BASE_URL=https://cdn.example.com/liversira .
# without Docker: ASSET_BASE_URL=... npm --prefix frontend run build, and ASSET_BASE_URL=... for the API
```

Point the CDN at this app as its origin for `/assets/*` only (a pull CDN). What changes:

* `index.html` loads its scripts, styles and fonts from `https://cdn.example.com/liversira/assets/...`;
* the API adds the CDN's origin to the Content-Security-Policy for scripts, styles, fonts and images,
  and sends the hashed files with `Access-Control-Allow-Origin: *` (module scripts and fonts load with
  CORS from another origin).

What never goes through the CDN: `index.html`, `/favicon.svg`, every `/api/...` call (`connect-src`
stays `'self'`), case images (`private, no-store`) and anything else behind sign-in. The phone app's
web version (`/app`) is not moved either. Unset (the default), the build is byte for byte the same as
before and so are the headers.

## Several instances (optional)

One instance serves the demo, and nothing below is needed for it. To run two or more behind a load
balancer (each instance loads its own copy of the models: about 1 GB of memory each):

```bash
echo "REDIS_URL=redis://redis:6379/0" >> .env
docker compose --profile lb up --build      # nginx on http://localhost:8080, two app instances, Redis
```

The `lb` profile (off unless named) adds a second instance (`app2`), Redis and nginx
(`deploy/nginx/nginx.conf`). Without `--profile lb`, `docker compose up` starts the same two services
as before. A managed load balancer should probe:

* `GET /healthz`: the process is alive (restart it when this fails);
* `GET /readyz`: 200 when the database answers `SELECT 1` and both models are loaded, else 503 with
  `{"checks": {"database": "ok", "models": {"cv": "loading", ...}}}`. The first probe starts loading
  the models in the background, so a new instance warms up before it gets traffic; a model whose files
  differ from their manifest never loads, so that instance never becomes ready. Health probes are not
  counted on the monitoring page's response times.

What each instance keeps for itself, and whether that is safe with several:

| State | With several instances |
|---|---|
| Sign-in and sign-up rate limit (`ratelimit.py`) | Per process by default, so N instances would allow N times the limit. With `REDIS_URL`: one sliding window in Redis for all (an atomic script; keys are hashes, so Redis holds no address or e-mail). A Redis error falls back to the process's own limit |
| Google sign-in: state and PKCE | Safe: a signed, HttpOnly cookie that any instance can check with the shared `LIVERSIRA_JWT_SECRET`. Every instance must have the same secret |
| Google sign-in: used tickets | Per process by default (a ticket could be traded once per instance within its 2 minutes, still only with its verifier). With `REDIS_URL`: once in all (`SET NX` that expires with the ticket) |
| Optional cache (`LIVERSIRA_CACHE=memory`) | Each instance has its own and sees only its own writes, so another instance's numbers can be up to `LIVERSIRA_CACHE_TTL_SECONDS` old. With `REDIS_URL` the cache and its invalidation are shared |
| Response times on the monitoring page | Per process by design: each instance shows its own window. Behind a round-robin balancer each window is a sample of the same traffic; for one view of all instances use tracing (`LIVERSIRA_TRACING`) |
| Background analysis (`Prefer: respond-async`) | Works, but **not durable**: the job's status is in the database (`analysis_jobs`), so any instance answers the poll, but the upload itself (image bytes and report) stays in the memory of the instance that accepted it. See the limits below |
| Case images and all data | Safe: in the database (`DatabaseStorage`), nothing on the instance's disk |
| Migrations at start | Safe: `python -m liversira_api.migrate` takes a PostgreSQL advisory lock, so when instances start together one migrates and the others wait, then find the schema current |
| Retention purge (`LIVERSIRA_DEMO_RETENTION_DAYS`) | Safe: every instance purges at start and hourly; `FOR UPDATE SKIP LOCKED` makes each expired case deleted (and audited) once |
| Models | Each instance loads its own; `/readyz` keeps it out until they are loaded |

Known limits, by design (no new service is required for one instance):

* **Redis failing after start.** Each instance then logs a warning per failed call and goes on with
  its own sign-in limit, its own list of used Google tickets and no cache. Requests keep working, but
  while Redis is down the limits are per instance again (N instances allow N times the limit, and a
  Google ticket could be traded once per instance within its 2 minutes, still only with its verifier).
  They are shared again as soon as Redis answers.
* **`/readyz` does not check Redis**, on purpose: Redis only holds limits and cached numbers that each
  instance can do without, so a Redis outage should not take every instance out of the load balancer
  at once. Watch Redis with its own health check and alert on the `Redis failed` warnings.
* **Background analyses are not durable.** The upload of a `Prefer: respond-async` request is kept in
  the memory of the instance that accepted it, in its worker queue; only the job's status is in the
  database. If that instance stops or crashes before the job finishes, nothing can run it again: the
  job stays pending and is reported failed (503, "upload the case again") after
  `LIVERSIRA_ANALYSIS_TIMEOUT_SECONDS` (default 600). The app then asks for a new upload. Making jobs
  recoverable would mean storing uploads before analysis and a shared queue, which is not done here.
  `LIVERSIRA_ANALYSIS_QUEUE=0` turns background analysis off: every upload is then analysed in its
  request, as before, header or not.
* **The Redis computation lock** of the cache lasts 10 s. A computation slower than that can run twice
  (on two instances), which is only extra work; each lock is released by its own computation only
  (a token, compare-and-delete), never by one that outlived it.

Checked locally with two uvicorn instances behind this nginx config on PostgreSQL, a sign-in limit of 4
per minute and 10 wrong passwords: 8 attempts got through before a 429 without Redis (4 per
instance), 4 with `REDIS_URL`. Both instances started their migrations together: one went from empty
to the newest revision, the other waited and found it up to date.

## Database migrations

The schema is managed by Alembic (`backend/migrations/versions/`). `0001` is the baseline: the
tables the live Neon database has had since the first deploy. Every start, on the Space and in the
Docker image, runs `python -m liversira_api.migrate` before the API, which

- applies every pending migration in **one transaction**: on PostgreSQL a migration that fails
  changes nothing, the start stops with the error in the Space's **Logs**, and the data is as it was;
- holds a PostgreSQL **lock** while it does, so two starts at once never migrate together (it works
  with Neon's pooled connection strings too);
- **adopts** a database made before migrations existed (by `create_all`): if its tables are exactly
  those of `0001`, it records `0001` as done and keeps every row; any other unknown schema stops the
  start instead of guessing.

In production the API also refuses to start on a database that is not at the newest migration, and
it never creates tables itself (in development it still does, for a quick local SQLite database).

Migrations added by the audit plan (all additive, each with a working downgrade):
`0002` inference records and model versions (existing cases are backfilled as `legacy_partial`),
`0003` image assets (existing images are copied and hash-checked; `cases.image_data` keeps them),
`0004` roles, account status, token version and audit events, `0005` doctor profiles and
verification, `0006` patients, consent and CareLink, `0007` clinical reviews, decisions and patient
reports. Take a Neon branch before deploying them (see *Changing the schema*).

Migrations added by the performance checklist (additive, with a working downgrade): `0011`
composite indexes for the case and patient lists, `0012` the `analysis_jobs` table for background
case analysis (no patient data: ids, status, times and an error text; finished jobs are deleted
after a day). Background analysis runs in a thread of the API process, so no worker service is
needed; a job that was running when the process stopped is reported as failed after
`LIVERSIRA_ANALYSIS_TIMEOUT_SECONDS` and the app asks for a new upload. With several instances
behind a load balancer each runs its own jobs, and any instance can answer the poll (the job's status
is in the database, its upload only in the memory of the instance that accepted it: see *Several
instances*).

## Research-demo data protection

The public demo has open sign-up, so its data rules are enforced by the server, not by a hint:
identifiers are removed from each report by rules before it is read or stored (text printed on the image itself is not checked, and the app says so), images are
stored without metadata, and the Space should set **`LIVERSIRA_DEMO_RETENTION_DAYS`** (for example
`7`) so cases are deleted when they expire. Give existing cases an expiry once with
`python -m liversira_api.retention --backfill`. To stop new sign-ups, set
`LIVERSIRA_REGISTRATION_OPEN=false` (decision N-03).

**The first admin on the Space.** Admins never sign up. Add two Space **secrets**,
`LIVERSIRA_BOOTSTRAP_ADMIN_EMAIL` (an e-mail address: sign-in is by e-mail) and
`LIVERSIRA_BOOTSTRAP_ADMIN_PASSWORD` (8+ characters, a letter and a digit), then restart the Space.
The log shows `Admin bootstrap: created ...`. It runs once: an existing admin is never changed, and an
existing doctor or patient account with that e-mail is not promoted. Delete the password secret
afterwards; to change the password later, use `python -m liversira_api.identity.provision_admin`.

The patient features (patients, doctor-patient links, consent, patient reports) are **off in
production** by default. The Hugging Face Space is the graduation demo (test patients only), so its
`app.py` turns them on; set the Space variable **`LIVERSIRA_PHASE2_REGISTRY=false`** to turn them
off there. Leave them off anywhere else until the approvals listed in
`docs/architecture/IMPLEMENTATION_STATUS.md` are in.

### Changing the schema

After changing `backend/src/liversira_api/models.py`:

```bash
cd backend
alembic revision --autogenerate -m "what changed"      # review the new file in migrations/versions/
alembic upgrade head                                   # your local database
pytest tests/test_deploy.py                            # CI runs it on PostgreSQL too
```

The tests fail if the models and the migrations disagree, or if a migration cannot be undone and
applied again (`downgrade`). Merging to `main` deploys it, and the Space migrates Neon as it starts.

Keep a migration safe for the data already there: add a column as nullable or with a
`server_default`, and copy data before dropping or renaming anything. Before a migration that drops
or rewrites data, make a backup branch in Neon (**Branches → Create branch** from `main`): it is an
instant copy, and the free plan allows it.

`python -m liversira_api.migrate` reads `LIVERSIRA_DATABASE_URL` and can be run by hand, from
anywhere the backend is installed, to migrate a database before a deploy.
