import math
import sys
import tomllib
from pathlib import Path
from typing import Dict, List, Optional

from category import CONFIGURABLE_BRACKETS, BudgetBracket, Category
from errors import ConfigError

CONFIG_NAME = "config.toml"
LOCAL_CONFIG_NAME = "config.local.toml"  # Used instead of config.toml, never merged with it

DEFAULT_PORT = 8000

# Percentages of salary. Savings gets whatever the other goals leave.
DEFAULT_GOALS: Dict[BudgetBracket, float] = {BudgetBracket.NEEDS: 50, BudgetBracket.WANTS: 30}


def app_folder() -> Path:
    """The folder holding the released binary, or the project root when run from source."""
    if getattr(sys, "frozen", False):  # Set by PyInstaller
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent.parent


def find_config() -> Path:
    """Look for the config next to the app, then in the current folder.

    In each folder, a local config is used instead of the shared one.
    """
    folders = [app_folder(), Path.cwd()]
    for folder in folders:
        for name in (LOCAL_CONFIG_NAME, CONFIG_NAME):
            path = folder / name
            if path.is_file():
                return path
    searched = " or ".join(dict.fromkeys(str(folder) for folder in folders))
    raise ConfigError(f"No {CONFIG_NAME} found in {searched}")


class Config:
    """Configuration class to parse and store settings from TOML file."""

    def __init__(self, config_path: Optional[str] = None):
        self.config_path = Path(config_path) if config_path else find_config()
        self._database: Path = Path()
        self._backups: Optional[Path] = None
        self._port: int = DEFAULT_PORT
        self._categories: List[Category] = []
        self._goals: Dict[BudgetBracket, float] = {}
        self._load_config()

    def _load_config(self):
        """Load and parse the TOML configuration file."""
        try:
            with open(self.config_path, "rb") as f:  # tomllib requires binary mode thus use (rb)
                config_data = tomllib.load(f)
        except FileNotFoundError as e:
            raise ConfigError(f"Configuration file not found: {self.config_path}") from e
        except OSError as e:
            raise ConfigError(f"Could not read {self.config_path}: {e}") from e
        except (tomllib.TOMLDecodeError, UnicodeDecodeError) as e:
            raise ConfigError(f"Invalid TOML in {self.config_path}: {e}") from e

        database = self._parse_database(config_data)
        backups = self._parse_backups(config_data)
        port = self._parse_port(config_data)
        categories = self._parse_categories(config_data)
        goals = self._parse_goals(config_data)

        self._database = database
        self._backups = backups
        self._port = port
        self._categories = categories
        self._goals = goals

    def _parse_database(self, config_data: dict) -> Path:
        value = config_data.get("database")
        if not isinstance(value, str) or not value.strip():
            raise ConfigError(f"database must be set to a file path in {self.config_path}")
        # A relative path is relative to the config file, not the current folder
        return self.config_path.resolve().parent / value

    def _parse_backups(self, config_data: dict) -> Optional[Path]:
        value = config_data.get("backups")
        if value is None:
            return None
        if not isinstance(value, str) or not value.strip():
            raise ConfigError(f"backups must be a folder path in {self.config_path}")
        return self.config_path.resolve().parent / value

    def _parse_port(self, config_data: dict) -> int:
        value = config_data.get("port", DEFAULT_PORT)
        is_whole = isinstance(value, int) and not isinstance(value, bool)
        if not is_whole or not 1 <= value <= 65535:
            raise ConfigError(f"port in {self.config_path} must be a whole number from 1 to 65535")
        return value

    def _parse_categories(self, config_data: dict) -> List[Category]:
        brackets = ", ".join(CONFIGURABLE_BRACKETS)
        table = config_data.get("categories", {})
        if not isinstance(table, dict):
            raise ConfigError(
                f"categories in {self.config_path} must be a [categories] table "
                f"with lists named {brackets}"
            )

        categories = []
        seen = set()
        for name, items in table.items():
            if name not in CONFIGURABLE_BRACKETS:
                raise ConfigError(
                    f"Unknown budget bracket '{name}' in {self.config_path}. Use {brackets}"
                )
            bracket = BudgetBracket(name)
            if not isinstance(items, list) or not all(isinstance(i, str) for i in items):
                raise ConfigError(f"'{name}' in {self.config_path} must be a list of category names")
            for item in items:
                key = item.strip().casefold()  # Categories are matched ignoring case
                if not key:
                    raise ConfigError(f"'{name}' in {self.config_path} has a category with no name")
                if key in seen:
                    raise ConfigError(f"Category '{item}' is listed more than once in {self.config_path}")
                seen.add(key)
                categories.append(Category(item, bracket))
        return categories

    def _parse_goals(self, config_data: dict) -> Dict[BudgetBracket, float]:
        table = config_data.get("goals", {})
        if not isinstance(table, dict):
            raise ConfigError(f"goals in {self.config_path} must be a [goals] table")

        goals = dict(DEFAULT_GOALS)
        for name, value in table.items():
            if name not in DEFAULT_GOALS:
                raise ConfigError(
                    f"Unknown goal '{name}' in {self.config_path}. Use {', '.join(DEFAULT_GOALS)}; "
                    "savings gets the rest"
                )
            is_number = isinstance(value, (int, float)) and not isinstance(value, bool)
            if not is_number or not math.isfinite(value) or not 0 <= value <= 100:
                raise ConfigError(
                    f"The '{name}' goal in {self.config_path} must be a percentage from 0 to 100"
                )
            goals[BudgetBracket(name)] = value

        savings = 100 - sum(goals.values())
        if savings < 0:
            raise ConfigError(f"The goals in {self.config_path} add up to more than 100%")
        goals[BudgetBracket.SAVINGS] = savings
        return goals

    @property
    def database(self) -> Path:
        return self._database

    @property
    def backups(self) -> Optional[Path]:
        """The folder for the daily copies of the database, or None if they aren't used."""
        return self._backups

    @property
    def port(self) -> int:
        """Where the web app listens."""
        return self._port

    @property
    def categories(self) -> List[Category]:
        return self._categories.copy()

    @property
    def goals(self) -> Dict[BudgetBracket, float]:
        """The goal for each budget bracket, as a percentage of salary."""
        return self._goals.copy()

    def __repr__(self):
        return f"Config(database='{self.database}', categories={self.categories})"
