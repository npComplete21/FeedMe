"""Run FeedMe checks against a disposable local PostgreSQL server."""

import argparse
import os
import secrets
import shutil
import socket
import subprocess
import sys
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic, sleep
from urllib.request import ProxyHandler, build_opener

LOOPBACK = "127.0.0.1"
SMOKE_EMAIL = "recipes@example.test"
SMOKE_RECIPE = "Smoke Test Tomato Pasta"
DB_USER = "feedme_local"


@contextmanager
def running(command: list[str]) -> Iterator[subprocess.Popen]:
    with subprocess.Popen(command) as process:
        try:
            yield process
        finally:
            if process.poll() is None:
                process.terminate()
                try:
                    process.wait(timeout=8)
                except subprocess.TimeoutExpired:
                    process.kill()


def wait_until(process: subprocess.Popen, ready: Callable[[], bool], label: str) -> None:
    deadline = monotonic() + 20
    while monotonic() < deadline:
        if process.poll() is not None:
            raise SystemExit(f"{label} exited during startup (status {process.returncode}).")
        if ready():
            return
        sleep(0.2)
    raise SystemExit(f"{label} did not become ready in 20 seconds.")


def accepts_database_connections(unix_socket: str) -> bool:
    import psycopg

    try:
        with psycopg.connect(host=unix_socket, user=DB_USER, dbname="postgres", connect_timeout=2):
            return True
    except psycopg.OperationalError:
        return False


@contextmanager
def postgres(root: Path) -> Iterator[None]:
    data = str(root / "data")
    unix_socket = str(root)
    subprocess.run(
        [
            "initdb",
            "-D",
            data,
            "-U",
            DB_USER,
            "--auth-local=trust",
            "--auth-host=reject",
            "--no-locale",
            "--encoding=UTF8",
        ],
        check=True,
        stdout=subprocess.DEVNULL,
    )
    with running(["postgres", "-D", data, "-h", "", "-k", unix_socket]) as process:
        wait_until(
            process,
            lambda: accepts_database_connections(unix_socket),
            "PostgreSQL",
        )
        yield


def local_port() -> int:
    with socket.socket() as listener:
        listener.bind((LOOPBACK, 0))
        return listener.getsockname()[1]


def serves_health(url: str) -> bool:
    try:
        with build_opener(ProxyHandler({})).open(url, timeout=1) as response:
            return response.status == 200
    except OSError:
        return False


def seed_recipe(password: str) -> None:
    from app.api.auth import hash_password
    from app.db import SessionLocal, engine
    from app.models import Ingredient, Recipe, RecipeIngredient, User

    with SessionLocal.begin() as session:
        user = User(email=SMOKE_EMAIL, password_hash=hash_password(password))
        recipe = Recipe(
            user=user,
            title=SMOKE_RECIPE,
            source_url="https://example.test/tomato-pasta",
            source_platform="website",
            steps=["Cook the pasta.", "Stir in tomatoes."],
            ingredients=[
                RecipeIngredient(ingredient=Ingredient(name=name)) for name in ("pasta", "tomato")
            ],
        )
        session.add(recipe)
    engine.dispose()


def smoke() -> None:
    password = secrets.token_urlsafe(16)
    subprocess.run([sys.executable, "-m", "alembic", "upgrade", "head"], check=True)
    seed_recipe(password)
    api_port = local_port()
    api_url = f"http://{LOOPBACK}:{api_port}"
    with running(
        [
            sys.executable,
            "-m",
            "uvicorn",
            "app.main:app",
            "--host",
            LOOPBACK,
            "--port",
            str(api_port),
        ]
    ) as api:
        wait_until(api, lambda: serves_health(f"{api_url}/health"), "FastAPI")
        os.environ["FEEDME_API_URL"] = api_url
        ui_port = local_port()
        ui_url = f"http://{LOOPBACK}:{ui_port}"
        with running(
            [
                sys.executable,
                "-m",
                "streamlit",
                "run",
                "app/ui/streamlit_app.py",
                "--server.headless=true",
                f"--server.address={LOOPBACK}",
                f"--server.port={ui_port}",
            ]
        ) as ui:
            wait_until(ui, lambda: serves_health(f"{ui_url}/_stcore/health"), "Streamlit")
            print(
                f"\nBrowser: {ui_url}\n"
                f"Seeded login: {SMOKE_EMAIL}\n"
                f"Seeded password: {password}\n"
                f"Registration code: {os.environ['FEEDME_REGISTRATION_CODE']}\n"
                "Press Ctrl-C to stop and discard the database.",
                flush=True,
            )
            raise SystemExit(ui.wait())


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("test", "smoke"))
    parser.add_argument("test_args", nargs=argparse.REMAINDER)
    args = parser.parse_args()
    if args.mode == "smoke" and args.test_args:
        parser.error("smoke does not accept test arguments")
    for tool in ("initdb", "postgres"):
        if not shutil.which(tool):
            parser.error(f"{tool} not found; put the PostgreSQL 16 bin directory on PATH")

    # macOS Unix-socket paths are limited to about 100 bytes; TMPDIR can be long.
    with TemporaryDirectory(prefix="feedme-", dir="/tmp") as temporary:
        root = Path(temporary)
        path = os.environ["PATH"]
        # This generated path is URL-safe as-is; percent escapes would be
        # interpreted by Alembic's INI configuration.
        database_url = f"postgresql+psycopg://{DB_USER}@/postgres?host={temporary}"
        os.environ.clear()
        os.environ.update(
            {
                "PATH": path,
                "HOME": temporary,
                "PYTHON_DOTENV_DISABLED": "1",
                "DATABASE_URL": database_url,
                "TEST_DATABASE_URL": database_url,
                "JWT_SECRET_KEY": secrets.token_hex(32),
                "FEEDME_REGISTRATION_CODE": secrets.token_hex(16),
                "STREAMLIT_BROWSER_GATHER_USAGE_STATS": "false",
            }
        )
        with postgres(root):
            if args.mode == "test":
                result = subprocess.run(
                    [sys.executable, "-m", "pytest", *args.test_args], check=False
                )
                raise SystemExit(result.returncode)
            smoke()


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        pass
