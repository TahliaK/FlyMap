"""Load daily Bureau of Meteorology weather CSV reports for analysis."""

from __future__ import annotations

import csv
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path
from typing import Iterable


@dataclass(frozen=True, slots=True)
class DailyWeather:
    """Measurements recorded for one day; unavailable values are ``None``."""

    date: date
    minimum_temperature: float | None
    maximum_temperature: float | None
    wind_direction_9am: str | None
    wind_direction_3pm: str | None
    wind_speed_9am: float | None
    wind_speed_3pm: float | None
    rain_total: float | None


class WeatherData:
    """Parse a BOM daily weather report into :class:`DailyWeather` records.

    The CSV may contain report metadata before its header (as BOM exports do).
    Records are available through ``records`` and can be filtered or analyzed
    with ordinary Python operations.
    """

    COLUMNS = {
        "date": "Date",
        "minimum_temperature": "Minimum temperature",
        "maximum_temperature": "Maximum temperature",
        "rain_total": "Rainfall",
        "wind_direction_9am": "9am wind direction",
        "wind_direction_3pm": "3pm wind direction",
        "wind_speed_9am": "9am wind speed",
        "wind_speed_3pm": "3pm wind speed",
    }

    def __init__(self, csv_path: str | Path | None = None) -> None:
        self._records: list[DailyWeather] = []
        self.source_path: Path | None = None
        if csv_path is not None:
            self.load(csv_path)

    @property
    def records(self) -> list[DailyWeather]:
        """Return a copy of the parsed daily records."""
        return self._records.copy()

    def __iter__(self) -> Iterable[DailyWeather]:
        return iter(self._records)

    def __len__(self) -> int:
        return len(self._records)

    @staticmethod
    def _decode(raw: bytes) -> str:
        # ``utf-16`` can decode arbitrary even-length byte streams without a
        # BOM, producing garbage instead of raising. Only select it when the
        # file declares its byte order.
        encodings = ["utf-8-sig"]
        if raw.startswith((b"\xff\xfe", b"\xfe\xff")):
            encodings.insert(0, "utf-16")
        encodings.append("cp1252")
        for encoding in encodings:
            try:
                return raw.decode(encoding)
            except UnicodeDecodeError:
                continue
        raise ValueError("Could not decode weather report as UTF-8, UTF-16, or Windows text.")

    @staticmethod
    def _number(value: str | None) -> float | None:
        value = (value or "").strip()
        if not value:
            return None
        try:
            return float(value)
        except ValueError as exc:
            raise ValueError(f"Expected a number in weather report, got {value!r}.") from exc

    @staticmethod
    def _direction(value: str | None) -> str | None:
        value = (value or "").strip()
        return value or None

    @classmethod
    def _find_header(cls, lines: list[str]) -> int:
        for index, line in enumerate(lines):
            if "Date" in line and "Minimum temperature" in line and "Rainfall" in line:
                return index
        raise ValueError("Could not find the weather report header row.")

    def load(self, csv_path: str | Path) -> list[DailyWeather]:
        """Read ``csv_path`` and replace the current records."""
        source_path = Path(csv_path)
        text = self._decode(source_path.read_bytes())
        lines = text.splitlines()
        header_index = self._find_header(lines)
        reader = csv.DictReader(lines[header_index:])
        headers = {str(key).strip(): key for key in (reader.fieldnames or []) if key is not None}
        missing = [name for name, prefix in self.COLUMNS.items()
                   if not any(header.startswith(prefix) for header in headers)]
        if missing:
            raise ValueError("Weather report is missing required columns: " + ", ".join(missing))

        def value(row: dict[str | None, str | None], prefix: str) -> str | None:
            header = next(header for header in headers if header.startswith(prefix))
            return row.get(headers[header])

        parsed: list[DailyWeather] = []
        for line_number, row in enumerate(reader, start=header_index + 2):
            date_text = (value(row, "Date") or "").strip()
            if not date_text:
                continue
            try:
                day = datetime.strptime(date_text, "%Y-%m-%d").date()
            except ValueError as exc:
                raise ValueError(f"Invalid date on CSV line {line_number}: {date_text!r}.") from exc
            parsed.append(DailyWeather(
                date=day,
                minimum_temperature=self._number(value(row, "Minimum temperature")),
                maximum_temperature=self._number(value(row, "Maximum temperature")),
                wind_direction_9am=self._direction(value(row, "9am wind direction")),
                wind_direction_3pm=self._direction(value(row, "3pm wind direction")),
                wind_speed_9am=self._number(value(row, "9am wind speed")),
                wind_speed_3pm=self._number(value(row, "3pm wind speed")),
                rain_total=self._number(value(row, "Rainfall")),
            ))
        if not parsed:
            raise ValueError("The weather report contains no daily data rows.")
        self._records = parsed
        self.source_path = source_path
        return self.records


if __name__ == '__main__':
    weather = WeatherData("sampleData/IDCJDW6050.202611.csv")
    for day in weather.records:
        print(day.date, day.minimum_temperature, day.rain_total)
