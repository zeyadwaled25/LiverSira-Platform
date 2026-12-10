# Deployment

LiverSira runs as one Docker image: the FastAPI backend, the frozen models from `ml/` and the built
web app, all on one port and one origin. The demo deployment is:

| Piece | Where | Cost |
|---|---|---|
| App (image built from this repository) | [Hugging Face Spaces](https://huggingface.co/docs/hub/spaces-sdks-docker), Docker Space, CPU basic | Free |
| Database (users, cases with their images) | [Neon](https://neon.com/docs/introduction/free-plan) PostgreSQL | Free |

The repository stays private: the Space holds only a generated `Dockerfile` and `README.md`, and
its build clones this repository at one commit with a read-only GitHub token. After CI passes on
`main`, the `deploy` workflow sends the Space a Dockerfile pinned to that commit and the Space rebuilds.

Free Spaces sleep after a while without visitors and take a minute or two to wake up: open the
link a few minutes before a presentation. A Space's own disk is wiped on every restart, which is
why the data lives in Neon (images are stored in the database too).

## Set up once

1. **Neon database.** Create a free account at [neon.com](https://neon.com) and a project (region
   close to Europe, e.g. Frankfurt). Copy the connection string from **Connect**:
   `postgresql://…@ep-….neon.tech/neondb?sslmode=require`. The tables are created on the first start.
2. **GitHub token for the Space.** GitHub → Settings → Developer settings → Fine-grained tokens →
   Generate: repository access *Only select repositories* → `LiverSira-Platform`, permission
   **Contents: Read-only**. Pick an expiry after the presentation.
3. **Hugging Face Space.** Create a free account at [huggingface.co](https://huggingface.co), then
   **New Space**: name `liversira`, SDK **Docker** (blank template), hardware **CPU basic (free)**,
   visibility **Public**. In the Space's **Settings → Variables and secrets** add three *secrets*:

   | Secret | Value |
   |---|---|
   | `GITHUB_TOKEN` | the token from step 2 |
   | `LIVERSIRA_DATABASE_URL` | the Neon connection string from step 1 |
   | `LIVERSIRA_JWT_SECRET` | 48 random characters: `python -c "import secrets; print(secrets.token_urlsafe(48))"` |

4. **Hugging Face token for GitHub.** Hugging Face → Settings → Access Tokens → Create: type
   **Write**. In this GitHub repository → Settings → Secrets and variables → Actions:
   - secret `HF_TOKEN` = that token
   - variable `HF_SPACE` = `<your-hf-username>/liversira`
5. **Deploy.** Actions → **deploy** → *Run workflow* (later merges to `main` deploy by themselves).
   The Space builds for about 10 minutes, then the app is at `https://<user>-liversira.hf.space`.
6. **Check it:** `python deploy/smoke_test.py https://<user>-liversira.hf.space --image scan.png`
   signs up a throwaway user, analyses the image and deletes the case.

The report (NLP) model's files are not in Git, so on the Space report analysis says it is
unavailable and image analysis works, as in local development.

## Run the same image locally

```bash
git -C ml lfs pull                                     # the image model's checkpoints
echo "LIVERSIRA_JWT_SECRET=$(python -c 'import secrets; print(secrets.token_urlsafe(48))')" > .env
docker compose up --build                              # app + PostgreSQL on http://localhost:8000
python deploy/smoke_test.py http://localhost:8000
```

## Other hosts

The image runs anywhere that runs a Docker image and gives it about 1 GB of memory. It reads
`PORT` (default 7860), needs `LIVERSIRA_JWT_SECRET`, and uses `LIVERSIRA_DATABASE_URL`; without
a database URL it falls back to SQLite inside the container and says so in the log, so data is lost
on restart. Build it from a checkout whose `ml/` checkpoints are pulled from Git LFS.

## Database migrations

The container runs `alembic upgrade head` before it starts the API. After changing
`backend/src/liversira_api/models.py`:

```bash
cd backend
alembic revision --autogenerate -m "what changed"      # review the new file in migrations/versions/
alembic upgrade head
```

A test fails if the models and the migrations disagree. A local SQLite database made before
migrations existed (by `create_all`) can be marked as up to date with `alembic stamp head`.
