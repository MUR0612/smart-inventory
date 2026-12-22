"""Container entry point: python -m app"""

import logging
import os
import sys

import uvicorn

from app.core.config import ConfigError, load_settings
from app.core.logging import configure_logging, log_event
from app.main import create_app

EXIT_CONFIG = 78  # EX_CONFIG in sysexits.h


def main() -> int:
    configure_logging("INFO")
    try:
        settings = load_settings(os.environ)
    except ConfigError as error:
        log_event(logging.CRITICAL, "invalid_configuration", variables=error.problems)
        return EXIT_CONFIG
    configure_logging(settings.log_level)
    uvicorn.run(
        create_app(settings),
        host="0.0.0.0",  # inside the container; Compose publishes on 127.0.0.1 only
        port=8000,
        workers=1,  # import sessions will live in this process
        http="h11",
        ws="none",
        lifespan="on",
        log_config=None,
        access_log=False,
        proxy_headers=False,
        server_header=False,
        timeout_graceful_shutdown=20,
        h11_max_incomplete_event_size=32 * 1024,
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
