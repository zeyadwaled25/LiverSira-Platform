# syntax=docker/dockerfile:1.7
# One image with the API, the frozen models (ml/), the built web app and the phone app's web version
# (/app), all on one port.
#
#   docker compose up --build            # with PostgreSQL, http://localhost:8000
#
# The image model's checkpoints must be real files, not Git LFS pointers: run `git -C ml lfs pull` first.
# Used locally and in CI; the free Hugging Face deployment runs the same code without Docker (DEPLOY.md).

FROM scratch AS source
COPY . /src

FROM node:22-slim AS web
WORKDIR /web
COPY --from=source /src/frontend/package.json /src/frontend/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY --from=source /src/frontend/ ./
# Optional: load the hashed JS/CSS/fonts from a CDN (docker build --build-arg ASSET_BASE_URL=https://...).
# Empty (the default): from the app, as before.
ARG ASSET_BASE_URL=""
RUN npm run build

# The phone app's web version (mobile/), served at /app: an iPhone adds it to the home screen.
FROM node:22-slim AS phone
WORKDIR /phone
COPY --from=source /src/mobile/package.json /src/mobile/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY --from=source /src/mobile/ ./
ENV EXPO_NO_TELEMETRY=1
RUN npm run build:web

FROM python:3.12-slim
# The CPU build of torch: a much smaller image, and no host here has a GPU.
ARG TORCH_INDEX=https://download.pytorch.org/whl/cpu
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1 PIP_DISABLE_PIP_VERSION_CHECK=1
RUN useradd --create-home --uid 1000 app
WORKDIR /app
# LiverSira-AI first: it changes least and holds torch, so its layer stays cached.
COPY --from=source /src/ml /app/ml
RUN pip install ${TORCH_INDEX:+--extra-index-url "$TORCH_INDEX"} -e /app/ml
COPY --from=source /src/backend /app/backend
# tracing: OpenTelemetry, loaded only with LIVERSIRA_TRACING=true (backend/src/liversira_api/tracing.py)
# redis: state shared by several instances (cache, sign-in limit, Google tickets), loaded only with REDIS_URL
RUN pip install -e "/app/backend[postgres,tracing,redis]"
COPY --from=web /web/dist /app/web
COPY --from=phone /phone/dist /app/web/app
COPY --from=source --chmod=755 /src/deploy/start.sh /app/start.sh

# The same address at run time, for the Content-Security-Policy.
ARG ASSET_BASE_URL=""
ENV ASSET_BASE_URL=${ASSET_BASE_URL}
ENV LIVERSIRA_ENV=production \
    LIVERSIRA_ML_ROOT=/app/ml \
    LIVERSIRA_STATIC_DIR=/app/web \
    HF_HOME=/tmp/huggingface \
    PORT=7860
USER app
EXPOSE 7860
CMD ["/app/start.sh"]
