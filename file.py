"""Project paths and CSV output handling."""

from __future__ import annotations

import csv
from pathlib import Path


class FileHandler:
    """Centralizes project-relative input, data, and output paths."""

    def __init__(self, root: str | Path | None = None) -> None:
        self.ROOT = Path(root).resolve() if root else Path(__file__).resolve().parent
        self.DATA_DIR = self.ROOT / "data"
        self.SAMPLE_DATA_DIR = self.ROOT / "sampleData"
        self.OUTPUT_DIR = self.ROOT / "output"

    def output_path(self, filename: str) -> Path:
        self.OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
        return self.OUTPUT_DIR / filename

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
