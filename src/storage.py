import json
import os
import shutil
from pathlib import Path
from typing import Any

from errors import ExCalError


def read_json(path: str | Path) -> Any:
    """Read a data file, refusing to continue if it is not valid JSON."""
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except (json.JSONDecodeError, UnicodeDecodeError) as e:
        raise corrupt_file_error(path, e) from e
    except OSError as e:
        raise ExCalError(f"Could not read {path}: {e}") from e


def write_json(path: str | Path, data: Any) -> None:
    """
    Write a data file atomically.

    The data goes to a temporary file that then replaces the original, so a
    failed or interrupted write leaves the original intact.
    """
    target = Path(os.path.realpath(path))  # Keep symlinks pointing at the real file
    tmp = target.with_name(f".{target.name}.tmp")
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)
            f.flush()
            os.fsync(f.fileno())
        if target.exists():
            shutil.copymode(target, tmp)
        os.replace(tmp, target)
    except OSError as e:
        try:
            tmp.unlink(missing_ok=True)
        except OSError:
            pass
        raise ExCalError(f"Could not save {path}: {e}") from e


def corrupt_file_error(path: str | Path, reason: Exception) -> ExCalError:
    return ExCalError(
        f"{path} is corrupt and was left unchanged ({reason}). "
        "Repair the file or move it away, then try again."
    )
