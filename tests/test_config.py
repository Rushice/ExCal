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
    def write(text, folder=".", name="config.toml"):
        path = tmp_path / folder / name
        path.parent.mkdir(exist_ok=True)
        path.write_text(text)
        return str(path)

    return write


def test_database_is_relative_to_the_config_and_not_created(write_config, tmp_path, monkeypatch):
    path = write_config("database = 'a/b.db'\n" + CATEGORIES)
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    monkeypatch.chdir(elsewhere)

    config = Config(path)
    assert config.database == tmp_path / "a" / "b.db"
    assert not (tmp_path / "a").exists()
    assert [(c.name, c.budget_bracket) for c in config.categories] == [
        ("Food", "needs"),
        ("Travel", "wants"),
    ]


@pytest.mark.parametrize(
    "text, message",
    [
        (CATEGORIES, "database must be set"),
        ("database = ''\n", "database must be set"),
        ("database = 5\n", "database must be set"),
        ("database = 'd'\ncategories = ['Food']\n", "must be a \\[categories\\] table"),
        ("database = 'd'\n[categories]\nneed = ['Food']\n", "Unknown budget bracket 'need'"),
        ("database = 'd'\n[categories]\nneeds = 'Food'\n", "must be a list"),
        ("database = 'd'\n[categories]\nneeds = ['Food']\nwants = ['food']\n", "more than once"),
        ("database = 'd'\n[categories]\nneeds = ['Food', ' ']\n", "no name"),
        ("database = 'd'\n[categories]\n'piggy bank' = ['Japan']\n", "Unknown budget bracket 'piggy bank'"),
        ("database = \n", "Invalid TOML"),
    ],
)
def test_bad_config_gives_a_clear_error(write_config, text, message):
    with pytest.raises(ExCalError, match=message):
        Config(write_config(text))


@pytest.fixture
def config_folders(tmp_path, monkeypatch):
    """Empty folders standing in for the two ExCal looks for its config in."""
    app, cwd = tmp_path / "app", tmp_path / "cwd"
    app.mkdir()
    cwd.mkdir()
    monkeypatch.setattr(config_module, "app_folder", lambda: app)
    monkeypatch.chdir(cwd)
    return app, cwd


def test_config_is_found_next_to_the_app_then_in_the_current_folder(write_config, config_folders):
    app, cwd = config_folders

    with pytest.raises(ExCalError, match="No config.toml found"):
        Config()
    write_config("database = 'd'\n", "cwd")
    assert Config().database == cwd / "d"
    write_config("database = 'd'\n", "app")
    assert Config().database == app / "d"


@pytest.mark.parametrize("folder", ["app", "cwd"])
def test_local_config_is_used_instead_of_the_one_beside_it(
    write_config, config_folders, tmp_path, folder
):
    write_config("database = 'shared'\n", folder)
    write_config("database = 'local'\n", folder, "config.local.toml")
    assert Config().database == tmp_path / folder / "local"


@pytest.mark.parametrize(
    "app_name, cwd_name",
    [("config.toml", "config.local.toml"), ("config.local.toml", "config.toml")],
)
def test_config_next_to_the_app_is_used_first_whichever_name_it_has(
    write_config, config_folders, app_name, cwd_name
):
    app, _ = config_folders
    write_config("database = 'd'\n", "app", app_name)
    write_config("database = 'd'\n", "cwd", cwd_name)
    assert Config().database == app / "d"


def test_local_config_is_not_merged_with_the_shared_one(write_config, config_folders):
    write_config("database = 'd'\n" + CATEGORIES + "[goals]\nneeds = 60\n", "app")
    write_config("database = 'd'\n", "app", "config.local.toml")
    config = Config()
    assert config.categories == []
    assert config.goals == {"needs": 50, "wants": 30, "savings": 20}


def test_error_names_the_local_config_when_it_is_used(write_config, config_folders):
    app, _ = config_folders
    write_config("database = 'd'\n", "app")
    write_config(CATEGORIES, "app", "config.local.toml")
    with pytest.raises(ExCalError) as error:
        Config()
    assert str(error.value) == (
        f"database must be set to a file path in {app / 'config.local.toml'}"
    )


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
    assert Config(write_config("database = 'd'\n" + text)).goals == expected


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
        Config(write_config("database = 'd'\n" + text))


def test_port(write_config):
    assert Config(write_config("database = 'd'\n")).port == 8000
    assert Config(write_config("database = 'd'\nport = 9000\n")).port == 9000


@pytest.mark.parametrize("value", ["0", "65536", "-1", "'8000'", "80.5", "true"])
def test_an_invalid_port_gives_a_clear_error(write_config, value):
    path = write_config(f"database = 'd'\nport = {value}\n")
    with pytest.raises(ExCalError) as error:
        Config(path)
    assert str(error.value) == f"port in {path} must be a whole number from 1 to 65535"


def test_backups_is_optional_and_relative_to_the_config(write_config, tmp_path):
    assert Config(write_config("database = 'd'\n")).backups is None
    assert Config(write_config("database = 'd'\nbackups = 'a/b'\n")).backups == tmp_path / "a" / "b"
    assert Config(write_config("database = 'd'\nbackups = '/a/b'\n")).backups == Path("/a/b")
    assert not (tmp_path / "a").exists()


@pytest.mark.parametrize("value", ["''", "' '", "5", "true"])
def test_an_invalid_backups_folder_gives_a_clear_error(write_config, value):
    path = write_config(f"database = 'd'\nbackups = {value}\n")
    with pytest.raises(ExCalError) as error:
        Config(path)
    assert str(error.value) == f"backups must be a folder path in {path}"
