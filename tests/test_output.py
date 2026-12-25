import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).parent.parent


def test_text_the_output_cannot_encode_does_not_crash(tmp_path):
    shutil.copytree(ROOT / "src", tmp_path / "src", ignore=shutil.ignore_patterns("__pycache__"))
    (tmp_path / "config.toml").write_text("database = 'd.db'\n[categories]\nneeds = ['Food']\n")

    def run(*args):
        return subprocess.run(
            [sys.executable, "src/main.py", *args],
            cwd=tmp_path,
            env={**os.environ, "PYTHONIOENCODING": "cp1252"},
            capture_output=True,
            encoding="cp1252",
        )

    added = run("add", "5", "Food", "寿司")
    assert (added.returncode, added.stderr) == (0, "")
    assert "? Added $5.00 to Food" in added.stdout
    assert run("view").returncode == 0
