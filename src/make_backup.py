"""
Saves today's copy of the database in the backups folder, and deletes the oldest ones.

It is safe to run while ExCal is in use. Running it again on the same day replaces that
day's copy.
"""

import sqlite3
import sys
from contextlib import closing
from datetime import date

from backups import copy_name, delete_old_copies, new_copy
from config import Config
from errors import ExCalError

BUSY_TIMEOUT = 60  # Seconds. Nobody is waiting for this, unlike in the app


def main() -> None:
    config = Config()
    folder = config.backups
    if folder is None:
        raise ExCalError(f"backups isn't set in {config.config_path}, so there is nowhere to copy to")
    today = date.today()
    copy = folder / copy_name(today)
    if config.database.resolve() == copy.resolve():
        raise ExCalError(f"The database {config.database} is named like one of its own backups")

    folder.mkdir(parents=True, exist_ok=True)
    with new_copy(folder, today) as unfinished:
        # rw rather than the default, which would create a missing database
        source_uri = f"{config.database.resolve().as_uri()}?mode=rw"
        with (
            closing(sqlite3.connect(source_uri, uri=True, timeout=BUSY_TIMEOUT)) as source,
            closing(sqlite3.connect(unfinished)) as target,
        ):
            source.backup(target)
            target.execute("PRAGMA journal_mode = DELETE")  # So that the copy is a single file
    print(f"Saved {copy}")
    delete_old_copies(folder)


if __name__ == "__main__":
    try:
        main()
    except (ExCalError, sqlite3.Error, OSError) as e:
        sys.exit(f"Error: Could not back up the database: {e}")
