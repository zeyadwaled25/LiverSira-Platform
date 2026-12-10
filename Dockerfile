# syntax=docker/dockerfile:1.7
# One image with the API, the frozen models (ml/) and the built web app, all on one port.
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
RUN npm run build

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
RUN pip install -e "/app/backend[postgres]"
COPY --from=web /web/dist /app/web
COPY --from=source --chmod=755 /src/deploy/start.sh /app/start.sh

ENV LIVERSIRA_ENV=production \
    LIVERSIRA_ML_ROOT=/app/ml \
    LIVERSIRA_STATIC_DIR=/app/web \
    HF_HOME=/tmp/huggingface \
    PORT=7860
USER app
EXPOSE 7860
CMD ["/app/start.sh"]
