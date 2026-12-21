import math
import sys
import tomllib
from pathlib import Path
from typing import Dict, List, Optional

from category import CONFIGURABLE_BRACKETS, PIGGY_BANK_CATEGORY, BudgetBracket, Category
from errors import ExCalError

CONFIG_NAME = "config.toml"

# Percentages of salary. Savings gets whatever the other goals leave.
DEFAULT_GOALS: Dict[BudgetBracket, float] = {BudgetBracket.NEEDS: 50, BudgetBracket.WANTS: 30}


def app_folder() -> Path:
    """The folder holding the released binary, or the project root when run from source."""
    if getattr(sys, "frozen", False):  # Set by PyInstaller
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent.parent


def find_config() -> Path:
    """Look for the config next to the app, then in the current folder."""
    candidates = [app_folder() / CONFIG_NAME, Path.cwd() / CONFIG_NAME]
    for path in candidates:
        if path.is_file():
            return path
    folders = " or ".join(dict.fromkeys(str(path.parent) for path in candidates))
    raise ExCalError(f"No {CONFIG_NAME} found in {folders}")


class Config:
    """Configuration class to parse and store settings from TOML file."""

    def __init__(self, config_path: Optional[str] = None):
        self.config_path = Path(config_path) if config_path else find_config()
        self._data_folder: str = ""
        self._categories: List[Category] = []
        self._goals: Dict[BudgetBracket, float] = {}
        self._load_config()

    def _load_config(self):
        """Load and parse the TOML configuration file."""
        try:
            with open(self.config_path, "rb") as f:  # tomllib requires binary mode thus use (rb)
                config_data = tomllib.load(f)
        except FileNotFoundError as e:
            raise ExCalError(f"Configuration file not found: {self.config_path}") from e
        except OSError as e:
            raise ExCalError(f"Could not read {self.config_path}: {e}") from e
        except (tomllib.TOMLDecodeError, UnicodeDecodeError) as e:
            raise ExCalError(f"Invalid TOML in {self.config_path}: {e}") from e

        data_folder = self._parse_data_folder(config_data)
        categories = self._parse_categories(config_data)
        goals = self._parse_goals(config_data)

        if not data_folder.exists():
            print(f"Creating data folder {data_folder}")
        try:
            data_folder.mkdir(parents=True, exist_ok=True)
        except OSError as e:
            raise ExCalError(f"Could not create data folder {data_folder}: {e}") from e

        self._data_folder = str(data_folder)
        self._categories = categories
        self._goals = goals

    def _parse_data_folder(self, config_data: dict) -> Path:
        value = config_data.get("dataFolder")
        if not isinstance(value, str) or not value.strip():
            raise ExCalError(f"dataFolder must be set to a folder path in {self.config_path}")
        # A relative path is relative to the config file, not the current folder
        return self.config_path.resolve().parent / value

    def _parse_categories(self, config_data: dict) -> List[Category]:
        brackets = ", ".join(CONFIGURABLE_BRACKETS)
        table = config_data.get("categories", {})
        if not isinstance(table, dict):
            raise ExCalError(
                f"categories in {self.config_path} must be a [categories] table "
                f"with lists named {brackets}"
            )

        categories = []
        seen = set()
        for name, items in table.items():
            if name not in CONFIGURABLE_BRACKETS:
                raise ExCalError(
                    f"Unknown budget bracket '{name}' in {self.config_path}. Use {brackets}"
                )
            bracket = BudgetBracket(name)
            if not isinstance(items, list) or not all(isinstance(i, str) for i in items):
                raise ExCalError(f"'{name}' in {self.config_path} must be a list of category names")
            for item in items:
                key = item.strip().casefold()  # Categories are matched ignoring case
                if not key:
                    raise ExCalError(f"'{name}' in {self.config_path} has a category with no name")
                if key == PIGGY_BANK_CATEGORY.casefold():
                    raise ExCalError(
                        f"Category '{item}' is reserved for the built-in {PIGGY_BANK_CATEGORY} "
                        f"category. Remove it from {self.config_path}"
                    )
                if key in seen:
                    raise ExCalError(f"Category '{item}' is listed more than once in {self.config_path}")
                seen.add(key)
                categories.append(Category(item, bracket))
        return categories

    def _parse_goals(self, config_data: dict) -> Dict[BudgetBracket, float]:
        table = config_data.get("goals", {})
        if not isinstance(table, dict):
            raise ExCalError(f"goals in {self.config_path} must be a [goals] table")

        goals = dict(DEFAULT_GOALS)
        for name, value in table.items():
            if name not in DEFAULT_GOALS:
                raise ExCalError(
                    f"Unknown goal '{name}' in {self.config_path}. Use {', '.join(DEFAULT_GOALS)}; "
                    "savings gets the rest"
                )
            is_number = isinstance(value, (int, float)) and not isinstance(value, bool)
            if not is_number or not math.isfinite(value) or not 0 <= value <= 100:
                raise ExCalError(
                    f"The '{name}' goal in {self.config_path} must be a percentage from 0 to 100"
                )
            goals[BudgetBracket(name)] = value

        savings = 100 - sum(goals.values())
        if savings < 0:
            raise ExCalError(f"The goals in {self.config_path} add up to more than 100%")
        goals[BudgetBracket.SAVINGS] = savings
        return goals

    @property
    def data_folder(self) -> str:
        return self._data_folder

    @property
    def categories(self) -> List[Category]:
        return self._categories.copy()

    @property
    def goals(self) -> Dict[BudgetBracket, float]:
        """The goal for each budget bracket, as a percentage of salary."""
        return self._goals.copy()

    def __repr__(self):
        return f"Config(data_folder='{self.data_folder}', categories={self.categories})"
