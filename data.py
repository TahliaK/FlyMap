"""CSV data loading and synthetic demo dataset preparation."""

from __future__ import annotations

import csv
import random
import re
from pathlib import Path

from file import FileHandler


class DataHandler:
    """Owns the report rows and converts them to privacy-safe demo rows."""

    PERTH_CENTRES = (
        (-31.9523, 115.8613),  # Perth
        (-32.0569, 115.7439),  # Fremantle
        (-31.7460, 115.7660),  # Joondalup
        (-32.1450, 116.0150),  # Armadale
        (-31.9000, 115.9300),  # eastern suburbs
    )

    def __init__(self, file_handler: FileHandler | None = None) -> None:
        self.file_handler = file_handler or FileHandler()
        self._headers: list[str] = []
        self._rows: list[dict[str, str]] = []
        self._source_path: Path | None = None

    @property
    def headers(self) -> list[str]:
        return self._headers.copy()

    @property
    def rows(self) -> list[dict[str, str]]:
        return self._rows.copy()

    @property
    def row_count(self) -> int:
        return len(self._rows)

    def read_csv(self, path: str | Path) -> None:
        """Load UTF-8/UTF-16 CSV or TSV exports, including the supplied sample."""
        source_path = Path(path)
        raw = source_path.read_bytes()
        text = None
        for encoding in ("utf-8-sig", "utf-16", "cp1252"):
            try:
                text = raw.decode(encoding)
                break
            except UnicodeDecodeError:
                continue
        if text is None:
            raise ValueError("Could not decode this file as UTF-8, UTF-16, or Windows text.")

        sample = text[:8192]
        try:
            dialect = csv.Sniffer().sniff(sample, delimiters=",\t;")
        except csv.Error:
            dialect = csv.excel_tab if "\t" in sample.splitlines()[0] else csv.excel
        rows = list(csv.DictReader(text.splitlines(), dialect=dialect))
        if not rows:
            raise ValueError("The selected file has no data rows.")

        self._headers = [str(header).strip() for header in rows[0] if header is not None]
        self._rows = [
            {str(key).strip(): (value or "").strip() for key, value in row.items() if key is not None}
            for row in rows
        ]
        self._source_path = source_path

    @staticmethod
    def _numeric_severity(value: str) -> float:
        match = re.search(r"\d+(?:\.\d+)?", value or "")
        return float(match.group()) if match else 1.0

    def get_map_data(self, severity_column: str, seed: int = 2026) -> list[dict[str, str]]:
        """Return synthetic map records; source PII is not copied."""
        if not self._rows:
            raise ValueError("Load a CSV or TSV file before creating map data.")
        if severity_column not in self._headers:
            raise ValueError(f"Unknown severity column: {severity_column}")

        rng = random.Random(seed)
        result = []
        for index, source_row in enumerate(self._rows, start=1):
            centre_lat, centre_lon = self.PERTH_CENTRES[(index - 1) % len(self.PERTH_CENTRES)]
            result.append({
                "record_id": f"DEMO-{index:03d}",
                "severity": f"{self._numeric_severity(source_row.get(severity_column, '1')):g}",
                "latitude": f"{centre_lat + rng.gauss(0, 0.018):.6f}",
                "longitude": f"{centre_lon + rng.gauss(0, 0.025):.6f}",
                "coordinate_type": "synthetic_demo",
            })
        return result

    def save_map_data(self, rows: list[dict[str, str]], name: str = "perth_demo.csv") -> Path:
        return self.file_handler.write_csv(rows, self.file_handler.output_path(name))
