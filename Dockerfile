# The ARQ worker (task 10.3). Built by the compose `worker` service: docker compose up -d worker
FROM ghcr.io/astral-sh/uv:python3.12-bookworm-slim

WORKDIR /app
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PROJECT_ENVIRONMENT=/opt/venv PYTHONUNBUFFERED=1

# Dependencies first, so code edits do not reinstall them.
COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-dev --no-install-project

COPY app ./app
COPY prompts ./prompts
RUN uv sync --locked --no-dev
COPY --chmod=755 docker/worker-entrypoint.sh /usr/local/bin/worker-entrypoint

ENTRYPOINT ["worker-entrypoint"]
CMD ["/opt/venv/bin/arq", "app.worker.WorkerSettings"]
