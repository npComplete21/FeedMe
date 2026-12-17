FROM python:3.13-slim

# See docker/api.Dockerfile for why the uid is pinned. Streamlit writes config
# and usage state under ~/.streamlit, so --create-home is what keeps it from
# failing on startup as a non-root user.
RUN useradd --create-home --uid 10001 appuser

WORKDIR /app

COPY --from=ghcr.io/astral-sh/uv:0.13.15 /uv /usr/local/bin/uv
ENV UV_PROJECT_ENVIRONMENT=/opt/venv
ENV PATH="/opt/venv/bin:$PATH"

COPY pyproject.toml uv.lock ./
COPY app ./app

RUN uv sync --locked --no-cache --no-editable --extra ui \
    && rm -f "$UV_PROJECT_ENVIRONMENT/.lock"

RUN chown -R appuser:appuser /app

USER appuser

EXPOSE 8501

CMD ["streamlit", "run", "app/ui/streamlit_app.py", "--server.address=0.0.0.0", "--server.port=8501"]
