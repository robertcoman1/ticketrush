"""Waits for the database, then applies the Alembic migrations under a PostgreSQL advisory lock.

All replicas run this at start-up; the lock makes sure only one of them migrates at a time.
"""
import logging
import time
from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import Engine, create_engine, func, select, text
from sqlalchemy.exc import OperationalError

from app.config import get_settings

MIGRATION_LOCK_ID = 74_310_001
ALEMBIC_INI = Path(__file__).resolve().parent.parent / "alembic.ini"

log = logging.getLogger("ticket-api.migrate")


def wait_for_database(engine: Engine, attempts: int = 60, delay_seconds: float = 2) -> None:
    for attempt in range(1, attempts + 1):
        try:
            with engine.connect() as connection:
                connection.execute(text("SELECT 1"))
            return
        except OperationalError:
            log.info("database not ready (attempt %d/%d)", attempt, attempts)
            time.sleep(delay_seconds)
    raise RuntimeError("the database did not become available")


def run_migrations(engine: Engine) -> None:
    with engine.connect() as connection:
        connection.execute(select(func.pg_advisory_lock(MIGRATION_LOCK_ID)))
        connection.commit()
        try:
            config = Config(str(ALEMBIC_INI))
            config.attributes["connection"] = connection
            command.upgrade(config, "head")
        finally:
            connection.execute(select(func.pg_advisory_unlock(MIGRATION_LOCK_ID)))
            connection.commit()


def main() -> None:
    logging.basicConfig(level=logging.INFO)
    engine = create_engine(get_settings().sqlalchemy_url())
    wait_for_database(engine)
    run_migrations(engine)
    engine.dispose()


if __name__ == "__main__":
    main()
