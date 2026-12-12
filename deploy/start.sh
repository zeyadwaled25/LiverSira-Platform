#!/bin/sh
# Container start: bring the database up to date, then run the API (which also serves the web app).
set -e
cd /app/backend

if [ -z "${LIVERSIRA_DATABASE_URL:-}" ]; then
    export LIVERSIRA_DATABASE_URL="sqlite:////tmp/liversira.db"
    echo "WARNING: LIVERSIRA_DATABASE_URL is not set. Using SQLite inside the container:" \
         "accounts and cases are lost when it restarts." >&2
fi

python -m liversira_api.migrate
# One worker: each worker would load its own copy of the models.
# Proxy headers are trusted from LIVERSIRA_FORWARDED_ALLOW_IPS (audit F-21): set it to the proxy's
# address where it is known. "*" stays the default for hosts whose proxy address changes.
exec uvicorn liversira_api.main:app --host 0.0.0.0 --port "${PORT:-7860}" \
    --proxy-headers --forwarded-allow-ips "${LIVERSIRA_FORWARDED_ALLOW_IPS:-*}"
