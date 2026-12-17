"""Wait for the Compose database from the host before running migrations."""

import os
from time import monotonic, sleep

from sqlalchemy import create_engine
from sqlalchemy.engine import make_url
from sqlalchemy.exc import ArgumentError, OperationalError
from sqlalchemy.pool import NullPool


def main() -> None:
    try:
        url = make_url(os.environ.get("DATABASE_URL", ""))
    except (ArgumentError, ValueError):
        raise SystemExit("Set DATABASE_URL to your local PostgreSQL TCP URL in .env.") from None

    if (
        url.drivername != "postgresql+psycopg"
        or url.host not in {"localhost", "127.0.0.1", "::1"}
        or url.query.keys() & {"host", "hostaddr", "service"}
    ):
        raise SystemExit("DATABASE_URL must point to local PostgreSQL over TCP.")

    engine = create_engine(url, connect_args={"connect_timeout": 2}, poolclass=NullPool)
    try:
        deadline = monotonic() + 30
        while True:
            try:
                with engine.connect() as connection:
                    connection.exec_driver_sql("SELECT 1")
                print("Local PostgreSQL is ready.")
                return
            except OperationalError:
                if monotonic() >= deadline:
                    raise SystemExit(
                        "PostgreSQL did not accept the local DATABASE_URL within 30 seconds. "
                        "Check the Compose database, published port, and .env."
                    ) from None
                sleep(0.5)
    finally:
        engine.dispose()


if __name__ == "__main__":
    main()
