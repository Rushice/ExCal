"""
Fetches new copies of the database from the computer that runs ExCal, over SSH.

Run it on another computer, so that losing the first one doesn't lose the data. Once this one
holds a good copy from today or yesterday, it records the time on the other, where the web app
warns if that stops happening.
"""

import argparse
import shlex
import subprocess
import sys
from datetime import date, timedelta
from pathlib import Path

from backups import (
    FETCH_RECORD,
    KEPT_COPIES,
    copy_name,
    delete_old_copies,
    find_copy_dates,
    held_copy_dates,
    new_copy,
)
from errors import ExCalError

# Fail, rather than wait forever for a password or a computer that has gone
SSH = ["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=20", "-o", "ServerAliveInterval=15"]


class Remote:
    """The backups folder on the computer that runs ExCal."""

    def __init__(self, host: str, folder: str):
        self.host = host
        self.folder = folder

    def run(self, command: str, output: int | object = subprocess.PIPE) -> str:
        """Run a shell command in the folder. An interrupted one fails, as ssh reports it."""
        command = f"cd {shlex.quote(self.folder)} && {command}"
        result = subprocess.run(
            [*SSH, "--", self.host, command], stdin=subprocess.DEVNULL, stdout=output, text=True
        )
        if result.returncode:
            raise ExCalError(f"ssh to {self.host} failed with status {result.returncode}")
        return result.stdout or ""


def fetch(remote: Remote, folder: Path) -> bool:
    """Return whether everything worked. Raise an error if there is no good recent copy."""
    available = find_copy_dates(remote.run("ls").splitlines())
    if not available:
        raise ExCalError(f"There are no backups in {remote.folder} on {remote.host}")
    newest = available[-1]
    folder.mkdir(parents=True, exist_ok=True)

    # Fetched even if it is already here, in case either copy has changed since
    download(remote, folder, newest)
    all_fetched = True
    held = held_copy_dates(folder)
    for day in sorted({*available, *held})[-KEPT_COPIES:]:
        if day not in held:
            try:
                download(remote, folder, day)
            except ExCalError as e:
                print(f"Error: {e}", file=sys.stderr)
                all_fetched = False
    delete_old_copies(folder)

    today = date.today()
    if newest not in (today, today - timedelta(days=1)):
        raise ExCalError(f"The newest backup is from {newest}, not today or yesterday")
    # The other computer's clock, since that is what the web app compares it with
    remote.run(
        f"date -u +%Y-%m-%dT%H:%M:%SZ > .{FETCH_RECORD}.unfinished && "
        f"mv .{FETCH_RECORD}.unfinished {FETCH_RECORD}"
    )
    return all_fetched


def download(remote: Remote, folder: Path, day: date) -> None:
    with new_copy(folder, day) as unfinished:
        with open(unfinished, "wb") as file:
            remote.run(f"cat {copy_name(day)}", output=file)
    print(f"Fetched {copy_name(day)}")


def main() -> bool:
    parser = argparse.ArgumentParser(description="Fetch ExCal's backups from another computer")
    parser.add_argument("host", help="the computer that runs ExCal, as you would give it to ssh")
    parser.add_argument("remote_folder", help="its backups folder, relative to your home folder there")
    parser.add_argument("folder", type=Path, help="where to keep the copies on this computer")
    args = parser.parse_args()
    return fetch(Remote(args.host, args.remote_folder), args.folder)


if __name__ == "__main__":
    try:
        sys.exit(0 if main() else 1)
    except (ExCalError, OSError) as e:
        sys.exit(f"Error: {e}")
