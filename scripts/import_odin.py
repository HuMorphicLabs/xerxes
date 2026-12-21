"""Local import and launch without writing a database password to disk."""

import os
from getpass import getpass
from pathlib import Path

import psycopg
from dotenv import load_dotenv
from psycopg.conninfo import make_conninfo
from start_odin import main as studio

from xerxes.cognition.odin.database.bulk import migrate


def main() -> int:
    os.chdir(Path(__file__).resolve().parents[1])
    load_dotenv(".env.odin")
    url = os.getenv("XERXES_DATABASE_URL")
    if url:
        connection = psycopg.connect(url, connect_timeout=5)
    else:
        while True:
            password = getpass("Local XerXes password for postgres (hidden, Enter to cancel): ")
            if not password:
                print("Import cancelled.")
                return 0
            url = make_conninfo(
                host="localhost", port=5432, dbname="XerXes", user="postgres", password=password
            )
            try:
                connection = psycopg.connect(url, connect_timeout=5)
                break
            except psycopg.OperationalError as exc:
                if exc.sqlstate != "28P01" and "password authentication failed" not in str(exc).lower():
                    raise
                print("PostgreSQL rejected that password. Please try again.")
    with connection as db:
        report = migrate(db)
    print(report)
    os.environ.update(XERXES_DATABASE_URL=url, XERXES_ODIN_DB="postgresql")
    return studio()


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except psycopg.Error as exc:
        raise SystemExit(
            f"PostgreSQL import failed ({exc.sqlstate or 'connection'}). Check login and schema."
        ) from None
