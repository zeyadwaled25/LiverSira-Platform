# LiverSira Platform

The web platform for [LiverSira-AI](https://github.com/zeyadwaled25/LiverSira-AI): a FastAPI
backend and a React web app around its frozen liver models, built from the MVP-1 UI design.
Users sign up, open a case with one liver ultrasound image and, optionally, the radiology report
from the same examination, review both results with the report evidence and review flags, and
find the case again in their history. Before analysis each image goes through visible checks
(file, size, Doppler/CEUS colour, blur, exposure, ultrasound frame, and a liver confirmation). The
web app works in English and Arabic (right-to-left, IBM Plex Sans Arabic).

> Research prototype for a graduation project. Not a medical device; not for diagnosis or treatment.

| Folder | What |
|---|---|
| `backend/` | FastAPI: JWT accounts, SQLAlchemy database (SQLite or PostgreSQL), prediction endpoints, history |
| `frontend/` | React + Vite + TypeScript web app |
| `deploy/` | Container start script, Hugging Face Space and bundle builder, end-to-end smoke test ([DEPLOY.md](DEPLOY.md)) |
| `ml/` | [LiverSira-AI](https://github.com/zeyadwaled25/LiverSira-AI) as a git submodule, pinned to a commit: the frozen models and their code |

The models are not copied here. The API loads them from `ml/`, so the platform always runs
the exact frozen version the submodule points to. To move to a newer model release:
`git -C ml fetch && git -C ml checkout <commit>`, then commit the new pointer.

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

The report model's files are not in Git (see the LiverSira-AI README). Until they are copied
into `ml/`, report analysis answers 503 and image analysis works.

Settings, endpoints and what is stored: [API.md](API.md).

## Deployment

One Docker image serves the API, the models and the web app on one port. `docker compose up --build`
runs it locally with PostgreSQL. The demo runs on a free Hugging Face Gradio Space that loads the code
from a private Hugging Face repository, with a free Neon database, deployed from `main` by GitHub Actions. Setup and migrations: [DEPLOY.md](DEPLOY.md).

## Tests

```bash
cd backend && pytest        # API tests with fake models, migrations, deployment
cd frontend && npm test     # UI tests for the design's test cases C1-C6
```

CI runs both on every push and pull request.
