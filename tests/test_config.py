import re
import tomllib
from pathlib import Path

import pytest

import config as config_module
from config import Config
from errors import ExCalError

ROOT = Path(__file__).parent.parent
CATEGORIES = "[categories]\nneeds = ['Food']\nwants = ['Travel']\n"


@pytest.fixture
def write_config(tmp_path):
    def write(text, folder="."):
        path = tmp_path / folder / "config.toml"
        path.parent.mkdir(exist_ok=True)
        path.write_text(text)
        return str(path)

    return write


def test_nested_data_folder_is_created_relative_to_the_config(write_config, tmp_path, monkeypatch):
    path = write_config("dataFolder = 'a/b'\n" + CATEGORIES)
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    monkeypatch.chdir(elsewhere)

    config = Config(path)
    assert Path(config.data_folder) == tmp_path / "a" / "b"
    assert Path(config.data_folder).is_dir()
    assert [(c.name, c.budget_bracket) for c in config.categories] == [
        ("Food", "needs"),
        ("Travel", "wants"),
    ]


def test_reload_replaces_categories(write_config):
    config = Config(write_config("dataFolder = 'd'\n" + CATEGORIES))
    write_config("dataFolder = 'd'\n[categories]\nsavings = ['Stocks']\n")
    config.reload()
    assert [c.name for c in config.categories] == ["Stocks"]


@pytest.mark.parametrize(
    "text, message",
    [
        (CATEGORIES, "dataFolder must be set"),
        ("dataFolder = ''\n", "dataFolder must be set"),
        ("dataFolder = 5\n", "dataFolder must be set"),
        ("dataFolder = 'd'\ncategories = ['Food']\n", "must be a \\[categories\\] table"),
        ("dataFolder = 'd'\n[categories]\nneed = ['Food']\n", "Unknown budget bracket 'need'"),
        ("dataFolder = 'd'\n[categories]\nneeds = 'Food'\n", "must be a list"),
        ("dataFolder = 'config.toml'\n", "Could not create data folder"),
        ("dataFolder = \n", "Invalid TOML"),
    ],
)
def test_bad_config_gives_a_clear_error(write_config, text, message):
    with pytest.raises(ExCalError, match=message):
        Config(write_config(text))


def test_config_is_found_next_to_the_app_then_in_the_current_folder(
    write_config, tmp_path, monkeypatch
):
    app, cwd = tmp_path / "app", tmp_path / "cwd"
    app.mkdir()
    cwd.mkdir()
    monkeypatch.setattr(config_module, "app_folder", lambda: app)
    monkeypatch.chdir(cwd)

    with pytest.raises(ExCalError, match="No config.toml found"):
        Config()
    write_config("dataFolder = 'd'\n", "cwd")
    assert Path(Config().data_folder) == cwd / "d"
    write_config("dataFolder = 'd'\n", "app")
    assert Path(Config().data_folder) == app / "d"


def test_readme_example_matches_the_shipped_config():
    [example] = re.findall(r"```toml\n(.*?)```", (ROOT / "README.md").read_text(), re.DOTALL)
    assert tomllib.loads(example) == tomllib.loads((ROOT / "config.toml").read_text())
