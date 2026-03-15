import json
import os
from pathlib import Path
from typing import List, Optional


class Config:
    """Configuration class to parse and store settings from JSON file."""

    def __init__(self, config_path: str = "config.json"):
        """
        Initialize Config by loading from JSON file.

        Args:
            config_path: Path to the JSON configuration file
        """
        self.config_path = Path(config_path)
        self._data_folder: Optional[str] = None
        self._categories: List[str] = []

        self._load_config()

    def _load_config(self):
        """Load and parse the JSON configuration file."""
        try:
            with open(self.config_path, "r", encoding="utf-8") as f:
                config_data = json.load(f)

            self._data_folder = config_data.get("dataFolder")
            self._categories = config_data.get("categories", [])

            if not os.path.exists(self.data_folder):
                print(
                    f"Warning: data folder does not exist {self._data_folder}, creating data folder"
                )
                os.mkdir(self.data_folder)

        except FileNotFoundError:
            raise FileNotFoundError(f"Configuration file not found: {self.config_path}")
        except json.JSONDecodeError as e:
            raise ValueError(f"Invalid JSON in configuration file: {e}")

    @property
    def data_folder(self) -> str:
        """Get the data folder path."""
        if self._data_folder is None:
            raise FileNotFoundError(f"Path does not exist {self._data_folder}")
        return self._data_folder

    @property
    def categories(self) -> List[str]:
        """Get the list of categories."""
        return self._categories.copy()  # Return a copy to prevent external modification

    def reload(self):
        """Reload the configuration from file."""
        self._load_config()

    def __repr__(self):
        return f"Config(data_folder='{self.data_folder}', categories={self.categories})"
