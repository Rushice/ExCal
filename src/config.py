import tomllib
import os
from pathlib import Path
from typing import List, Optional


class Config:
    """Configuration class to parse and store settings from TOML file."""

    def __init__(self, config_path: str = "config.toml"):
        self.config_path = Path(config_path)
        self._data_folder: Optional[str] = None
        self._categories: List[str] = []
        self._load_config()

    def _load_config(self):
        """Load and parse the TOML configuration file."""
        try:
            with open(self.config_path, "rb") as f:  # tomllib requires binary mode
                config_data = tomllib.load(f)

            self._data_folder = config_data.get("dataFolder")
            self._categories = config_data.get("categories", [])

            if not os.path.exists(self.data_folder):
                print(
                    f"Warning: data folder does not exist {self._data_folder}, creating data folder"
                )
                os.mkdir(self.data_folder)

        except FileNotFoundError:
            raise FileNotFoundError(f"Configuration file not found: {self.config_path}")
        except tomllib.TOMLDecodeError as e:
            raise ValueError(f"Invalid TOML in configuration file: {e}")

    @property
    def data_folder(self) -> str:
        if self._data_folder is None:
            raise ValueError(f"dataFolder not set in config")
        return self._data_folder

    @property
    def categories(self) -> List[str]:
        return self._categories.copy()

    def reload(self):
        self._load_config()

    def __repr__(self):
        return f"Config(data_folder='{self.data_folder}', categories={self.categories})"
