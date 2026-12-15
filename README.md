# LiverSira Platform

The web platform for [LiverSira-AI](https://github.com/zeyadwaled25/LiverSira-AI): a FastAPI
backend and a React web app around its frozen liver models, built from the MVP-1 UI design.
Users sign up, open a case with one liver ultrasound image and, optionally, the radiology report
from the same examination, review both results with the report evidence and review flags, and
find the case again in their history. Before analysis each image goes through visible checks
(file, size, Doppler/CEUS colour, blur, exposure, ultrasound frame, and a liver confirmation). The
web app works in English and Arabic (right-to-left, IBM Plex Sans Arabic).

> Research prototype for a graduation project. Not a medical device; not for diagnosis or treatment.

Roles (doctor, patient, system administrator), doctor verification, an audit trail, and a Phase 2
preview (patients, care links, consent, the doctor's review and patient reports) are built by the
[implementation plan](docs/architecture/PLATFORM_IMPLEMENTATION_AUDIT_AND_PLAN.md). Phase 2 is off by
default and accepts synthetic patients only. What is built, what is gated and the defaults used for
open decisions: [IMPLEMENTATION_STATUS.md](docs/architecture/IMPLEMENTATION_STATUS.md).

| Folder | What |
|---|---|
| `backend/` | FastAPI modular monolith: accounts and roles, policies, cases and inference records, review, Phase 2 care links (SQLite or PostgreSQL, Alembic) |
| `frontend/` | React + Vite + TypeScript web app |
| `mobile/` | React Native (Expo) app for Android (`.apk` in Releases) and iPhone (added to the home screen from `/app`): the doctor's and the patient's screens ([mobile/README.md](mobile/README.md)) |
| `deploy/` | Container start script, Hugging Face Space and bundle builder, end-to-end smoke test ([DEPLOY.md](DEPLOY.md)) |
| `ml/` | [LiverSira-AI](https://github.com/zeyadwaled25/LiverSira-AI) as a git submodule, pinned to a commit: the frozen models and their code |

The models are not copied here. The API loads them from `ml/`, so the platform always runs
the exact frozen version the submodule points to. It points to the tag `nlp-v1.0.0` (NLP release 1.0.0,
[model card](ml/docs/nlp/model_card.md)). The API refuses to serve the report model if a file of that
release differs from its manifest (`ml/results/nlp/release/nlp_1.0.0.json`). To move to a newer model
release: `git -C ml fetch --tags && git -C ml checkout <tag>`, then commit the new pointer.

## Quick start

```bash
git clone --recurse-submodules https://github.com/zeyadwaled25/LiverSira-Platform.git
cd LiverSira-Platform
git -C ml lfs pull                               # image model checkpoints (Git LFS)

cd backend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt                  # LiverSira-AI from ../ml, then the API
uvicorn liversira_api.main:app --reload          # API on http://127.0.0.1:8000/docs

cd ../frontend
npm install && npm run dev                       # web app on http://localhost:5173
```

The report model's files are not in Git (see the LiverSira-AI README). They are the assets of the
[`nlp-models-v1`](https://github.com/zeyadwaled25/liversira-platform/releases/tag/nlp-models-v1) release
([what they are, their hashes and licence](docs/releases/nlp-models-v1.md)). Until they are copied
into `ml/`, report analysis answers 503 and image analysis works.

Settings, endpoints and what is stored: [API.md](API.md).

## Deployment

One Docker image serves the API, the models and the web app on one port. `docker compose up --build`
runs it locally with PostgreSQL. The demo runs on a free Hugging Face Gradio Space that loads the code
from a private Hugging Face repository, with a free Neon database, deployed from `main` by GitHub Actions. Setup and migrations: [DEPLOY.md](DEPLOY.md).
Backups, restores and incidents: [docs/runbooks](docs/runbooks/).

## Tests

```bash
cd backend && pytest        # API tests with fake models, migrations, deployment
cd frontend && npm test     # UI tests for the design's test cases C1-C6
```

CI runs both on every push and pull request.

## Licence

The code in this repository is released under the [MIT License](LICENSE). It does not cover data or
model files: the `ml/` submodule has its own [licence and data notice](https://github.com/zeyadwaled25/LiverSira-AI#licence-and-data-notice),
and the report model files of the `nlp-models-v1` release are under CC BY-NC-SA 4.0, because they were
trained on AbdomenAtlas 3.0 report text ([details](docs/releases/nlp-models-v1.md)).
