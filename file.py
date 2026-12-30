"""Project paths and CSV output handling."""

from __future__ import annotations

import csv
import json
import os
from pathlib import Path
import sys


class FileHandler:
    """Centralizes FlyMap's per-user settings and output paths."""

    def __init__(self, root: str | Path | None = None) -> None:
        # ``root`` remains an explicit override for callers that need an
        # isolated project directory. Normal launches use a writable,
        # per-user location, including PyInstaller one-file builds where
        # ``__file__`` may resolve inside a temporary or read-only bundle.
        self.ROOT = Path(root).expanduser().resolve() if root else self._user_data_dir()
        self.DATA_DIR = self.ROOT / "data"
        self.SAMPLE_DATA_DIR = self.ROOT / "sampleData"
        self.OUTPUT_DIR = self.ROOT / "output"
        self.SETTINGS_PATH = self.ROOT / "settings.json"

    @staticmethod
    def _user_data_dir() -> Path:
        """Return the platform's conventional per-user application-data path."""
        if sys.platform == "win32":
            base = os.environ.get("LOCALAPPDATA") or os.environ.get("APPDATA")
            return (Path(base) if base else Path.home() / "AppData" / "Local") / "FlyMap"
        if sys.platform == "darwin":
            return Path.home() / "Library" / "Application Support" / "FlyMap"
        base = os.environ.get("XDG_DATA_HOME")
        return (Path(base) if base else Path.home() / ".local" / "share") / "FlyMap"

    def output_path(self, filename: str) -> Path:
        self.OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
        return self.OUTPUT_DIR / filename

    def load_settings(self) -> dict[str, str]:
        settings_path = self.SETTINGS_PATH
        if not settings_path.exists() and self.ROOT == self._user_data_dir():
            # Preserve settings from pre-bundled/source launches. Future saves
            # go to the per-user path above.
            legacy_root = Path(sys.executable).resolve().parent if getattr(sys, "frozen", False) else Path(__file__).resolve().parent
            legacy_path = legacy_root / "settings.json"
            if legacy_path.exists():
                settings_path = legacy_path
        if not settings_path.exists():
            return {}
        try:
            settings = json.loads(settings_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise ValueError(f"Could not read {self.SETTINGS_PATH.name}: {exc}") from exc
        if not isinstance(settings, dict):
            raise ValueError(f"{self.SETTINGS_PATH.name} must contain a JSON object.")
        return {str(key): str(value) for key, value in settings.items() if isinstance(value, (str, int, float))}

    def save_settings(self, settings: dict[str, str]) -> Path:
        self.SETTINGS_PATH.parent.mkdir(parents=True, exist_ok=True)
        self.SETTINGS_PATH.write_text(json.dumps(settings, indent=2) + "\n", encoding="utf-8")
        return self.SETTINGS_PATH

    @staticmethod
    def write_csv(rows: list[dict[str, str]], path: str | Path) -> Path:
        destination = Path(path)
        if not rows:
            raise ValueError("There is no map data to save.")
        destination.parent.mkdir(parents=True, exist_ok=True)
        with destination.open("w", newline="", encoding="utf-8") as handle:
            writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)
        return destination
