import re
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


@pytest.mark.parametrize(
    "text, message",
    [
        (CATEGORIES, "dataFolder must be set"),
        ("dataFolder = ''\n", "dataFolder must be set"),
        ("dataFolder = 5\n", "dataFolder must be set"),
        ("dataFolder = 'd'\ncategories = ['Food']\n", "must be a \\[categories\\] table"),
        ("dataFolder = 'd'\n[categories]\nneed = ['Food']\n", "Unknown budget bracket 'need'"),
        ("dataFolder = 'd'\n[categories]\nneeds = 'Food'\n", "must be a list"),
        ("dataFolder = 'd'\n[categories]\nneeds = ['Food']\nwants = ['food']\n", "more than once"),
        ("dataFolder = 'd'\n[categories]\nneeds = ['Food', ' ']\n", "no name"),
        ("dataFolder = 'd'\n[categories]\nsavings = ['Piggy bank']\n", "'Piggy bank' is reserved"),
        ("dataFolder = 'd'\n[categories]\nwants = [' PIGGY BANK']\n", "' PIGGY BANK' is reserved"),
        ("dataFolder = 'd'\n[categories]\n'piggy bank' = ['Japan']\n", "Unknown budget bracket 'piggy bank'"),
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


def test_readme_example_is_a_valid_config(write_config):
    # Not compared with config.toml, which people edit to suit themselves
    [example] = re.findall(r"```toml\n(.*?)```", (ROOT / "README.md").read_text(), re.DOTALL)
    config = Config(write_config(example))
    assert {c.budget_bracket for c in config.categories} == {"needs", "wants", "savings"}
    assert config.goals == {"needs": 50, "wants": 30, "savings": 20}


@pytest.mark.parametrize(
    "text, expected",
    [
        ("", {"needs": 50, "wants": 30, "savings": 20}),
        ("[goals]\nneeds = 60\n", {"needs": 60, "wants": 30, "savings": 10}),
        ("[goals]\nneeds = 70\nwants = 30\n", {"needs": 70, "wants": 30, "savings": 0}),
        ("[goals]\nneeds = 42.5\nwants = 0\n", {"needs": 42.5, "wants": 0, "savings": 57.5}),
    ],
)
def test_goals(write_config, text, expected):
    assert Config(write_config("dataFolder = 'd'\n" + text)).goals == expected


@pytest.mark.parametrize(
    "text, message",
    [
        ("goals = 50\n", "must be a \\[goals\\] table"),
        ("[goals]\nsavings = 20\n", "Unknown goal 'savings'.*savings gets the rest"),
        ("[goals]\nneeds = '50'\n", "percentage from 0 to 100"),
        ("[goals]\nneeds = true\n", "percentage from 0 to 100"),
        ("[goals]\nneeds = nan\n", "percentage from 0 to 100"),
        ("[goals]\nwants = -1\n", "percentage from 0 to 100"),
        ("[goals]\nneeds = 80\n", "more than 100%"),
    ],
)
def test_bad_goals_give_a_clear_error(write_config, text, message):
    with pytest.raises(ExCalError, match=message):
        Config(write_config("dataFolder = 'd'\n" + text))
