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
from typing import BinaryIO, Optional

from backups import (
    FETCH_RECORD,
    copy_name,
    delete_old_copies,
    find_copy_dates,
    held_copy_dates,
    is_whole,
    new_copy,
    newest_copies,
)
from errors import ExCalError

# Fail, rather than wait forever for a password or a computer that has gone
SSH = ["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=20", "-o", "ServerAliveInterval=15"]


class Remote:
    """The backups folder on the computer that runs ExCal."""

    def __init__(self, host: str, folder: str):
        self.host = host
        self.folder = folder

    def run(self, command: str, output: Optional[BinaryIO] = None) -> str:
        """
        Run a shell command in the folder. An interrupted one fails, as ssh reports it.

        Return what it printed or, if a file is given, write that there instead.
        """
        command = f"cd {shlex.quote(self.folder)} && {command}"
        result = subprocess.run(
            [*SSH, "--", self.host, command],
            stdin=subprocess.DEVNULL,
            stdout=output or subprocess.PIPE,
            text=True,
        )
        if result.returncode:
            raise ExCalError(f"ssh to {self.host} failed with status {result.returncode}")
        return result.stdout or ""


def fetch(remote: Remote, folder: Path) -> bool:
    """Return whether everything worked. Raise an error if there is no good recent copy."""
    today = date.today()
    listed = find_copy_dates(remote.run("ls").splitlines())
    available = [day for day in listed if day <= today]
    problems = []
    if len(available) < len(listed):
        problems.append(
            f"{remote.host} has backups dated in the future, such as {copy_name(listed[-1])}, "
            "which were not fetched. Check the date on both computers"
        )

    folder.mkdir(parents=True, exist_ok=True)
    held = held_copy_dates(folder)
    # A good copy is never fetched again: the other computer may have replaced its own since,
    # such as with one of a new, empty database
    good = {day for day in held if is_whole(folder, day)}
    has_new = False
    for day in reversed(newest_copies({*available, *held}, today)):
        if day in available and day not in good:
            try:
                download(remote, folder, day)
            except ExCalError as e:
                problems.append(str(e))
            else:
                good.add(day)
                has_new = True
    if has_new:
        delete_old_copies(folder, today)
    for problem in problems:
        print(f"Error: {problem}", file=sys.stderr)

    if good.isdisjoint({today, today - timedelta(days=1)}):
        raise ExCalError(
            f"There is no good backup from today or yesterday in {folder}. "
            f"Check that {remote.host} is still making them"
        )
    # The other computer's clock, since that is what the web app compares it with
    remote.run(
        f"date -u +%Y-%m-%dT%H:%M:%SZ > .{FETCH_RECORD}.unfinished && "
        f"mv .{FETCH_RECORD}.unfinished {FETCH_RECORD}"
    )
    return not problems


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
