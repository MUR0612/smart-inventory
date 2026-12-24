"""Check the invariants that the database constraints cannot express, for a restored database.

    python -m app.verify_data        # exit code 0: every item is consistent

Recomputes each identity key from the stored fields and the digest of each cover image, and checks that each item has
its state row. Prints counts only, never item data.
"""

import json
import os
import sys

from app.core.config import load_settings
from app.db.engine import build_engine
from app.db.uow import Database
from app.repositories import system
from app.services.duplicates import identity_of
from app.services.identity import identity_key


def main() -> int:
    # Reading every cover takes longer than any request may: this raises the limit of the server for a SELECT too.
    database = Database(build_engine(load_settings(os.environ).database, socket_timeout=3600))
    try:
        with database.read() as connection:
            total = mismatched = 0
            for row in system.identity_rows(connection):
                total += 1
                mismatched += identity_key(identity_of(row)) != bytes(row["identity_key"])
            without_state = system.items_without_state(connection)
            damaged = system.damaged_covers(connection)
    finally:
        database.dispose()
    found = {"identity_mismatches": mismatched, "items_without_state": without_state, "damaged_covers": damaged}
    print(json.dumps({"items": total, **found}))
    return 1 if any(found.values()) else 0


if __name__ == "__main__":
    sys.exit(main())
