import sys
import tomllib
from pathlib import Path
from typing import List, Optional

from category import BudgetBracket, Category
from errors import ExCalError

CONFIG_NAME = "config.toml"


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

        if not data_folder.exists():
            print(f"Creating data folder {data_folder}")
        try:
            data_folder.mkdir(parents=True, exist_ok=True)
        except OSError as e:
            raise ExCalError(f"Could not create data folder {data_folder}: {e}") from e

        self._data_folder = str(data_folder)
        self._categories = categories

    def _parse_data_folder(self, config_data: dict) -> Path:
        value = config_data.get("dataFolder")
        if not isinstance(value, str) or not value.strip():
            raise ExCalError(f"dataFolder must be set to a folder path in {self.config_path}")
        # A relative path is relative to the config file, not the current folder
        return self.config_path.resolve().parent / value

    def _parse_categories(self, config_data: dict) -> List[Category]:
        brackets = ", ".join(BudgetBracket)
        table = config_data.get("categories", {})
        if not isinstance(table, dict):
            raise ExCalError(
                f"categories in {self.config_path} must be a [categories] table "
                f"with lists named {brackets}"
            )

        categories = []
        for name, items in table.items():
            try:
                bracket = BudgetBracket(name)
            except ValueError as e:
                raise ExCalError(
                    f"Unknown budget bracket '{name}' in {self.config_path}. Use {brackets}"
                ) from e
            if not isinstance(items, list) or not all(isinstance(i, str) for i in items):
                raise ExCalError(f"'{name}' in {self.config_path} must be a list of category names")
            categories.extend(Category(item, bracket) for item in items)
        return categories

    @property
    def data_folder(self) -> str:
        return self._data_folder

    @property
    def categories(self) -> List[Category]:
        return self._categories.copy()

    def reload(self):
        self._load_config()

    def __repr__(self):
        return f"Config(data_folder='{self.data_folder}', categories={self.categories})"
