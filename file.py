"""Project paths and CSV output handling."""

from __future__ import annotations

import csv
import json
from pathlib import Path


class FileHandler:
    """Centralizes project-relative input, data, and output paths."""

    def __init__(self, root: str | Path | None = None) -> None:
        self.ROOT = Path(root).resolve() if root else Path(__file__).resolve().parent
        self.DATA_DIR = self.ROOT / "data"
        self.SAMPLE_DATA_DIR = self.ROOT / "sampleData"
        self.OUTPUT_DIR = self.ROOT / "output"
        self.SETTINGS_PATH = self.ROOT / "settings.json"

    def output_path(self, filename: str) -> Path:
        self.OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
        return self.OUTPUT_DIR / filename

    def load_settings(self) -> dict[str, str]:
        if not self.SETTINGS_PATH.exists():
            return {}
        try:
            settings = json.loads(self.SETTINGS_PATH.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise ValueError(f"Could not read {self.SETTINGS_PATH.name}: {exc}") from exc
        if not isinstance(settings, dict):
            raise ValueError(f"{self.SETTINGS_PATH.name} must contain a JSON object.")
        return {str(key): str(value) for key, value in settings.items() if isinstance(value, (str, int, float))}

    def save_settings(self, settings: dict[str, str]) -> Path:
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
