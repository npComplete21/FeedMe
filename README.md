# FeedMe

FeedMe collects recipes from Instagram, YouTube, and recipe websites, then helps you find recipes
you can make with the ingredients you have. A Streamlit UI calls the FastAPI API over HTTP.
Ingestion runs separately in a Celery worker using Redis, and recipes are stored in PostgreSQL.

## Start from a fresh clone

Use Python 3.13 (the version used in CI and the images), `make`, and
[uv 0.13.15](https://docs.astral.sh/uv/getting-started/installation/).
On macOS or Linux, put PostgreSQL 16's `initdb` and `postgres` on `PATH` for the isolated commands
below. No running database or Docker daemon is required for those commands.

```sh
make setup       # install Python, if needed, and sync all extras from uv.lock
make check       # Ruff lint and scoped format check, followed by strict mypy
make test-local  # real Postgres, pytest durations, and branch coverage
```

`make test-local` creates a temporary PostgreSQL cluster that listens only on a private Unix
socket. It ignores `.env`, injects synthetic auth settings, and drops the disposable cluster on
exit. To reproduce one failing test, pass e.g.
`make test-local PYTEST_FLAGS="-q tests/api/test_auth.py"`.
The default suite permits Python connections on loopback or Unix sockets only. To opt in to the
live integration tests separately, configure their credentials and a dedicated test database, then
run `uv run --no-sync pytest -m integration --force-enable-socket`. Those tests use external services
and may incur charges; CI does not run them.

### Browser smoke without paid services

After `make setup`, run `make smoke` and open the printed `127.0.0.1` URL in a private browser
window. The command starts FastAPI and Streamlit on free loopback ports, migrates and seeds a
disposable PostgreSQL database, and prints a synthetic login and registration code.

1. On the **Register** tab, register `new@example.test` with a throwaway password and the printed
   registration code. Under **Your recipes**, confirm **No recipes yet**. Log out.
2. Log in as `recipes@example.test` using the printed password. Under **Your recipes**, confirm
   **Smoke Test Tomato Pasta** appears.
3. Enter `pasta, tomato` under **What can I make?** and click **Find recipes**. Confirm
   **Smoke Test Tomato Pasta** is a **100% match**. Log out and confirm the login form returns.
4. Press Ctrl-C in the terminal to stop the servers and discard the database.

Do not submit an ingest or chat request in this smoke environment. It deliberately has no worker,
no provider credentials, and no production connection.

### Develop with the complete stack

Copy `.env.example` to `.env` on a fresh checkout. Generate the JWT secret and local registration
code with the commands in the template. Never add these values to Git. Set `ANTHROPIC_API_KEY` only
if you want to exercise real ingestion or chat. Keep `DATABASE_URL` and `REDIS_URL` pointed at your
local services. If your shell already exports these settings, unset them before using `.env`.

Start the dependencies and migrate the database. The readiness command checks the exact `DATABASE_URL`
from the host before Alembic runs:

```sh
docker compose up -d --wait --wait-timeout 60 db redis &&
  uv run --no-sync --env-file .env python scripts/wait_for_db.py &&
  uv run --no-sync --env-file .env alembic upgrade head
```

Once migrations succeed, run each of the following in a separate terminal from the repository root.
The API and worker read the same `.env` as the migration; the UI only needs the local API address.

```sh
uv run --no-sync --env-file .env uvicorn app.main:app --host 127.0.0.1 --reload
uv run --no-sync --env-file .env celery -A app.worker worker --loglevel=info
PYTHON_DOTENV_DISABLED=1 FEEDME_API_URL=http://127.0.0.1:8000 \
  uv run --no-sync streamlit run app/ui/streamlit_app.py --server.address=127.0.0.1
```

Open `http://127.0.0.1:8501`, register with your local registration code, and log in.
For API requests directly, `POST /auth/register` (email, password, registration code) or
`POST /auth/login` (email and password) returns the `access_token` for the
`Authorization: Bearer <token>` header. `GET /health` needs no token. API docs are at `/docs`.

To build all three images and launch the Docker stack instead, run `docker compose up -d --build`.
The Compose defaults publish app and dependency ports; use the isolated smoke procedure above if
you only need loopback access. Follow async ingestion via `docker compose logs -f worker`; a
queued request will not run if the worker is stopped. Use `docker compose down` to stop the stack.

See the [roadmap](docs/roadmap.md) for plans and the
[production runbook](docs/runbooks/production.md) for operations.
