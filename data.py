"""CSV loading and coordinate-column preparation."""

from __future__ import annotations

import csv
from collections.abc import Callable
from datetime import date, datetime
import re
from pathlib import Path

from file import FileHandler


class DataHandler:
    """Owns source report rows and extracts map-safe coordinate records."""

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

    @staticmethod
    def _parse_source_date(date_text: str) -> date | None:
        date_text = (date_text or "").strip()
        if not date_text:
            return None
        for date_format in (
            "%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%dT%H:%M",
            "%Y-%m-%d", "%d/%m/%Y %H:%M:%S", "%d/%m/%Y %H:%M", "%d/%m/%Y",
            "%d-%m-%Y %H:%M", "%d-%m-%Y", "%b %d %Y %H:%M", "%b %d %Y",
            "%b %d, %Y", "%B %d %Y", "%d %b %Y", "%d %b %y", "%d %B %Y",
        ):
            try:
                return datetime.strptime(date_text, date_format).date()
            except ValueError:
                continue
        try:
            return datetime.fromisoformat(date_text).date()
        except ValueError:
            return None

    @staticmethod
    def _display_date(date_text: str) -> str:
        parsed = DataHandler._parse_source_date(date_text)
        if parsed is None:
            return (date_text or "").strip()
        return f"{parsed.day} {parsed.strftime('%b %y')}"

    @staticmethod
    def _parse_filter_date(value: str) -> date | None:
        value = value.strip()
        if not value:
            return None
        try:
            return date.fromisoformat(value)
        except ValueError as exc:
            raise ValueError("Enter filter dates in YYYY-MM-DD format.") from exc

    def filter_rows_by_date(
        self,
        rows: list[dict[str, str]],
        date_column: str,
        start_value: str = "",
        end_value: str = "",
    ) -> list[dict[str, str]]:
        """Filter report rows by an inclusive date range."""
        start = self._parse_filter_date(start_value)
        end = self._parse_filter_date(end_value)
        if start and end and start > end:
            raise ValueError("The start of the time filter must be before its end.")
        if start is None and end is None:
            return rows
        if date_column not in self._headers:
            raise ValueError("Choose a date column before applying a time filter.")
        filtered = []
        for row in rows:
            row_date = self._parse_source_date(row.get(date_column, ""))
            if row_date is None:
                continue
            if start is not None and row_date < start:
                continue
            if end is not None and row_date > end:
                continue
            filtered.append(row)
        return filtered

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

    def get_coordinate_data(
        self,
        latitude_column: str,
        longitude_column: str,
        severity_column: str | None = None,
        rows: list[dict[str, str]] | None = None,
        progress_callback: Callable[[int, int], None] | None = None,
        date_column: str | None = None,
    ) -> list[dict[str, str]]:
        """Build map data from existing coordinate columns."""
        if not self._rows:
            raise ValueError("Load a CSV or TSV file before creating map data.")
        for column in (latitude_column, longitude_column):
            if column not in self._headers:
                raise ValueError(f"Unknown coordinate column: {column}")
        if severity_column and severity_column not in self._headers:
            raise ValueError(f"Unknown severity column: {severity_column}")
        if date_column and date_column not in self._headers:
            raise ValueError(f"Unknown date column: {date_column}")

        result = []
        source_rows = self._rows if rows is None else rows
        total = len(source_rows)
        for index, source_row in enumerate(source_rows, start=1):
            try:
                latitude = float(source_row.get(latitude_column, ""))
                longitude = float(source_row.get(longitude_column, ""))
            except (TypeError, ValueError):
                if progress_callback:
                    progress_callback(index, total)
                continue
            if not -90 <= latitude <= 90 or not -180 <= longitude <= 180:
                if progress_callback:
                    progress_callback(index, total)
                continue
            result_row = {
                "record_id": f"ROW-{index:05d}",
                "severity": f"{self._numeric_severity(source_row.get(severity_column, '1')):g}" if severity_column else "1",
                "latitude": f"{latitude:.6f}",
                "longitude": f"{longitude:.6f}",
                "coordinate_type": "source_columns",
            }
            if date_column:
                result_row["report_date"] = self._display_date(source_row.get(date_column, ""))
            result.append(result_row)
            if progress_callback:
                progress_callback(index, total)
        if not result:
            raise ValueError("No rows contained valid latitude/longitude values.")
        return result

    def save_map_data(self, rows: list[dict[str, str]], name: str = "map_data.csv") -> Path:
        return self.file_handler.write_csv(rows, self.file_handler.output_path(name))
