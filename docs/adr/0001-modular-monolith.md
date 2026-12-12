# ADR 0001 — Grow the backend as a modular monolith

- Status: accepted (Slice 0)
- Context: audit §2 and §8. The backend is one FastAPI app with routers that build ORM rows directly.
  The target domain (roles, verification, patients, consent, CareLink, reviews) needs explicit
  boundaries and deny-by-default policies, but not separate services.

## Decision

Keep FastAPI + SQLAlchemy + Alembic + React/Vite in one deployable. Grow `liversira_api` into
packages with one responsibility each, added one slice at a time and never moved in a big bang:

| Package | Responsibility |
|---|---|
| `ai/` | The only importer of `liversira_ai`: adapter, contracts, model registry |
| `policies/` | Pure, deny-by-default permission functions; unit-tested per action |
| `audit/` | Append-only audit events |
| `storage/` | `ImageStorage` protocol; database storage today, object storage later |
| `identity/` | Roles, account status, doctor profile and verification, admin provisioning |
| `registry/`, `care/`, `review/` | Phase 2 domain, behind default-off feature flags. As built (Slices 5–6) the care and review code is in `identity/patients.py`, `policies/patients.py`, `policies/review.py`, `routers/care.py` and `routers/review.py`; `registry/` waits for D-10 |

Routers stay thin: parse, resolve the `Actor` server-side, call policies, serialize with a
role-specific schema. Feature flags live in `Settings` and are published read-only at
`GET /api/capabilities` so the web app does not hard-code gates.

## Consequences

- No new infrastructure; one image still deploys to Docker and the Hugging Face Space.
- Existing modules (`cases.py`, `validation.py`, `routers/*`) keep their paths; new code imports them.
