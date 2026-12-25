"""
Saves today's copy of the database in the backups folder, and deletes the oldest ones.

It is safe to run while ExCal is in use. Running it again on the same day replaces that
day's copy.
"""

import sys
from datetime import date

from backups import copy_name, delete_old_copies, new_copy
from config import Config
from errors import ExCalError
from store import copy_database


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
        copy_database(config.database, unfinished)
    print(f"Saved {copy}")
    delete_old_copies(folder, today)


if __name__ == "__main__":
    try:
        main()
    except (ExCalError, OSError) as e:
        sys.exit(f"Error: Could not back up the database: {e}")
