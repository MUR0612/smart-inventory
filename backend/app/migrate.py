"""One-shot command: docker compose run --rm migrate"""

import logging
import os
import sys
from pathlib import Path

from app.core.config import ConfigError, load_migration_settings
from app.core.logging import configure_logging, log_event
from app.db.engine import build_engine
from app.db.migrations import MigrationError, migrate

DIRECTORY = Path("/srv/migrations")


def main(directory: Path = DIRECTORY) -> int:
    configure_logging("INFO")
    try:
        settings = load_migration_settings(os.environ)
    except ConfigError as error:
        log_event(logging.CRITICAL, "invalid_configuration", variables=error.problems)
        return 78
    # Changing a large table takes longer than any request may.
    engine = build_engine(settings.database, socket_timeout=600)
    try:
        applied = migrate(engine, directory, settings.application_user)
    except MigrationError as error:
        log_event(logging.CRITICAL, "migration_failed", exc=error.__cause__, reason=str(error))
        return 1
    finally:
        engine.dispose()
    log_event(logging.INFO, "schema_up_to_date", applied=applied)
    return 0


if __name__ == "__main__":
    sys.exit(main())
