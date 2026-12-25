"""
The daily copies of the database, kept both beside it and on the owner's PC.

The server only uses this to warn that the PC has stopped fetching them. make_backup.py and
fetch_backups.py do the rest. It only needs the standard library, so that they do too.
"""

import os
import re
import tempfile
import time
from contextlib import contextmanager
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Iterable, Iterator, List, Optional

from errors import DatabaseError, ExCalError
from store import check_copy

KEPT_COPIES = 30

# In the backups folder: when the PC last held a recent copy that passed its check
FETCH_RECORD = "last-fetch"
MAX_FETCH_AGE = timedelta(days=3)

# Only files with these names are ever deleted
COPY_NAME = re.compile(r"excal-backup-([0-9]{4}-[0-9]{2}-[0-9]{2})\.db")
UNFINISHED_NAME = re.compile(
    r"\.excal-backup-[0-9]{4}-[0-9]{2}-[0-9]{2}\.db-\w+\.unfinished(-journal|-wal|-shm)?"
)


# ── the warning ───────────────────────────────────────────────────────────────


def fetch_warning(folder: Path) -> Optional[str]:
    """What to warn the owner about, or None if their PC has fetched a recent copy."""
    now = datetime.now(timezone.utc)
    fetched = _read_fetch_time(folder)
    # A time from a clock that was wrong would otherwise hide the warning until that day
    if fetched is None or fetched > now + timedelta(days=1):
        return "Your PC has no recorded backup. Check that it is fetching them"
    if now - fetched > MAX_FETCH_AGE:
        return (
            f"Your PC last fetched a recent backup on {fetched.astimezone():%Y-%m-%d}. "
            "Check that backups are still being made and fetched"
        )
    return None


def _read_fetch_time(folder: Path) -> Optional[datetime]:
    try:
        fetched = datetime.fromisoformat((folder / FETCH_RECORD).read_text().strip())
    except (OSError, ValueError):
        return None
    return fetched if fetched.tzinfo else None


# ── the copies ────────────────────────────────────────────────────────────────


def copy_name(day: date) -> str:
    return f"excal-backup-{day.isoformat()}.db"


def find_copy_dates(names: List[str]) -> List[date]:
    """The dates of the copies among these file names, oldest first."""
    dates = []
    for name in names:
        match = COPY_NAME.fullmatch(name)
        if match:
            try:
                dates.append(date.fromisoformat(match[1]))
            except ValueError:
                pass  # Such as month 13, so it isn't one of ours
    return sorted(dates)


def held_copy_dates(folder: Path) -> List[date]:
    return find_copy_dates([path.name for path in folder.iterdir() if path.is_file()])


def is_whole(folder: Path, day: date) -> bool:
    """Whether the copy that this folder holds for that day passes its check."""
    try:
        check_copy(folder / copy_name(day))
    except DatabaseError:
        return False
    return True


def newest_copies(days: Iterable[date], today: date) -> List[date]:
    """
    The dates of the copies to keep, oldest first.

    Those dated in the future, by a clock that was wrong, are counted on their own. Otherwise
    they would push out the good ones.
    """
    ordered = sorted(days)
    past = [day for day in ordered if day <= today]
    future = [day for day in ordered if day > today]
    return past[-KEPT_COPIES:] + future[-KEPT_COPIES:]


@contextmanager
def new_copy(folder: Path, day: date) -> Iterator[Path]:
    """
    Give the block an empty file to fill, then check it and make it the copy for that day.

    It only takes the copy's name, and the place of any earlier copy for that day, once it is
    whole. If anything fails, it is deleted and nothing else changes.
    """
    name = copy_name(day)
    handle, unfinished_name = tempfile.mkstemp(".unfinished", f".{name}-", folder)
    os.close(handle)
    unfinished = Path(unfinished_name)
    try:
        yield unfinished
        try:
            check_copy(unfinished)
        except DatabaseError as e:
            raise ExCalError(f"{name} is damaged or incomplete, so it was not saved: {e}") from e
        with open(unfinished, "rb") as file:
            os.fsync(file.fileno())
        unfinished.replace(folder / name)
    finally:
        for suffix in ("", "-journal", "-wal", "-shm"):
            unfinished.with_name(unfinished.name + suffix).unlink(missing_ok=True)


def delete_old_copies(folder: Path, today: date) -> None:
    """Keep only the newest copies. Call it only after saving a new one."""
    held = held_copy_dates(folder)
    for day in set(held) - set(newest_copies(held, today)):
        (folder / copy_name(day)).unlink()
    # Left behind if the computer lost power. A recent one may still be in use
    for path in folder.iterdir():
        if UNFINISHED_NAME.fullmatch(path.name) and time.time() - path.stat().st_mtime > 86400:
            path.unlink()
