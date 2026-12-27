"""Profile persistence seam and desktop YAML adapter.

The seam moves whole profile documents between the domain and storage. The
domain owns state, validation, recovery, and migration; adapters own format
and platform details.
"""

import os
from typing import Protocol

import yaml


class ProfileStoreError(ValueError):
    """Raised when a stored profile document cannot be read or written."""


class ProfileStore(Protocol):
    """Seam for loading and saving the whole profile document."""

    def load(self) -> dict | None:
        """Return the stored document, or None when no document exists."""
        ...

    def save(self, document: dict) -> None:
        """Persist the complete profile document."""
        ...


class YamlProfileStore:
    """Desktop profile store persisting the profile document as YAML."""

    def __init__(self, config_dir: str):
        """Store profiles in config_dir/config.yaml."""
        self.config_dir = config_dir
        self.path = os.path.join(config_dir, "config.yaml")

    def load(self) -> dict | None:
        """Load the YAML profile document; None when missing, fail fast on invalid data."""
        if not os.path.exists(self.path):
            return None
        try:
            with open(self.path, encoding="utf-8") as f:
                data = yaml.safe_load(f)
        except yaml.YAMLError as e:
            raise ProfileStoreError(f"YAML parse error in config file: {e}") from e
        except OSError as e:
            raise ProfileStoreError(f"Cannot read profile config '{self.path}': {e}") from e
        if not isinstance(data, dict):
            raise ProfileStoreError("Configuration data must be a dictionary")
        return data

    def save(self, document: dict) -> None:
        """Write the profile document as YAML, creating the directory when needed."""
        try:
            os.makedirs(self.config_dir, exist_ok=True)
            with open(self.path, "w", encoding="utf-8") as f:
                yaml.safe_dump(document, f, default_flow_style=False, allow_unicode=True)
        except OSError as e:
            raise ProfileStoreError(f"Cannot write profile config '{self.path}': {e}") from e
