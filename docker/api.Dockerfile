FROM python:3.13-slim

# Explicit uid rather than letting useradd pick one, so the Phase 3 Kubernetes
# manifests can pin the same number in `runAsUser`. --create-home because
# several libraries expect a writable HOME and fail at runtime, not build time,
# without one.
RUN useradd --create-home --uid 10001 appuser

WORKDIR /app

COPY --from=ghcr.io/astral-sh/uv:0.13.15 /uv /usr/local/bin/uv
# Keep installed code and executables outside the application user's writable tree.
ENV UV_PROJECT_ENVIRONMENT=/opt/venv
ENV PATH="/opt/venv/bin:$PATH"

COPY pyproject.toml uv.lock alembic.ini ./
COPY app ./app
COPY migrations ./migrations

# uv's build-time .lock is writable by all users, but is not needed at runtime.
RUN uv sync --locked --no-cache --no-editable --extra api \
    && rm -f "$UV_PROJECT_ENVIRONMENT/.lock"

# /app has to be writable by appuser so CPython can write __pycache__ alongside
# the source. Left root-owned, that write fails silently - no error, just a cold
# bytecode cache on every single start.
RUN chown -R appuser:appuser /app

USER appuser

EXPOSE 8000

# Apply any pending migrations before serving. Safe for a single-instance
# stack because every migration in this project is additive/backward-
# compatible by convention - see ADR-0012 for the reasoning and its limits
# once there's more than one API replica. The ingredient merge is idempotent
# data cleanup that belongs with migrations (ADR-0027); k8s/api.yaml's init
# container runs the same pair.
CMD ["sh", "-c", "alembic upgrade head && python -m app.ingredients.dedup && uvicorn app.main:app --host 0.0.0.0 --port 8000"]
