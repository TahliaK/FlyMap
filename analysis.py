"""UI-independent summaries for report and daily weather data."""

from __future__ import annotations

from collections import defaultdict
from datetime import date, datetime
import math
import re
from typing import Any, Iterable


class DataAnalyzer:
    """Calculate report trends and report/weather associations.

    Inputs are plain report dictionaries and objects exposing the DailyWeather
    fields from :mod:`weatherdata`. Methods return plain dictionaries/lists so
    callers can render them in any interface.
    """

    DATE_FORMATS = (
        "%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%dT%H:%M:%S",
        "%Y-%m-%dT%H:%M", "%Y-%m-%d", "%d/%m/%Y %H:%M:%S",
        "%d/%m/%Y %H:%M", "%d/%m/%Y", "%d-%m-%Y %H:%M", "%d-%m-%Y",
        "%b %d %Y %H:%M", "%b %d %Y", "%b %d, %Y", "%B %d %Y",
        "%d %b %Y", "%d %b %y", "%d %B %Y",
    )

    @classmethod
    def parse_date(cls, value: Any) -> date | None:
        text = str(value or "").strip()
        if not text:
            return None
        for fmt in cls.DATE_FORMATS:
            try:
                return datetime.strptime(text, fmt).date()
            except ValueError:
                pass
        try:
            return datetime.fromisoformat(text).date()
        except ValueError:
            return None

    @staticmethod
    def _number(value: Any) -> float | None:
        match = re.search(r"\d+(?:\.\d+)?", str(value or ""))
        return float(match.group()) if match else None

    @staticmethod
    def _period(day: date, granularity: str) -> str:
        if granularity == "Weekly":
            iso = day.isocalendar()
            return f"{iso.year}-W{iso.week:02d}"
        if granularity == "Daily":
            return day.isoformat()
        return day.strftime("%Y-%m")

    def report_trends(
        self, rows: Iterable[dict[str, Any]], date_column: str,
        severity_column: str = "", granularity: str = "Monthly",
    ) -> dict[str, Any]:
        """Return report counts and mean severity by calendar period."""
        rows = list(rows)
        groups: dict[str, dict[str, Any]] = defaultdict(lambda: {"count": 0, "severity_total": 0.0, "severity_count": 0})
        dated = 0
        for row in rows:
            day = self.parse_date(row.get(date_column))
            if day is None:
                continue
            dated += 1
            group = groups[self._period(day, granularity)]
            group["count"] += 1
            severity = self._number(row.get(severity_column)) if severity_column else None
            if severity is not None:
                group["severity_total"] += severity
                group["severity_count"] += 1
        periods = []
        for label in sorted(groups):
            group = groups[label]
            periods.append({
                "period": label,
                "count": group["count"],
                "mean_severity": (group["severity_total"] / group["severity_count"]
                                  if group["severity_count"] else None),
            })
        return {"periods": periods, "dated_reports": dated, "undated_reports": len(rows) - dated}

    @staticmethod
    def to_csv_rows(trends: dict[str, Any], associations: dict[str, Any]) -> list[dict[str, Any]]:
        """Flatten calculated summaries into labeled rows for CSV export."""
        output = [{"section": "summary", "measure": "dated_reports", "value": trends.get("dated_reports")},
                  {"section": "summary", "measure": "undated_reports", "value": trends.get("undated_reports")},
                  {"section": "summary", "measure": "matched_weather_days", "value": associations.get("matched_days")},
                  {"section": "summary", "measure": "unmatched_report_days", "value": associations.get("unmatched_report_days")}]
        for item in trends.get("periods", []):
            output.append({"section": "reports_over_time", "measure": "reports_by_period",
                           "period": item["period"], "count": item["count"], "mean_severity": item["mean_severity"]})
        for measure, values in associations.get("correlations", {}).items():
            output.append({"section": "weather_correlation", "measure": measure,
                           "count_r": values["report_count"], "severity_r": values["mean_severity"]})
        for item in associations.get("wind_directions", []):
            output.append({"section": "wind_direction", "measure": item["period"],
                           "wind_direction": item["direction"], "matched_days": item["matched_days"],
                           "mean_report_count": item["mean_report_count"], "mean_severity": item["mean_severity"]})
        return output

    def weather_associations(
        self, rows: Iterable[dict[str, Any]], date_column: str,
        weather_records: Iterable[Any], severity_column: str = "",
    ) -> dict[str, Any]:
        """Aggregate daily reports and correlate counts/severity with weather."""
        daily: dict[date, dict[str, Any]] = defaultdict(lambda: {"count": 0, "severity_total": 0.0, "severity_count": 0})
        source_rows = list(rows)
        for row in source_rows:
            day = self.parse_date(row.get(date_column))
            if day is None:
                continue
            item = daily[day]
            item["count"] += 1
            severity = self._number(row.get(severity_column)) if severity_column else None
            if severity is not None:
                item["severity_total"] += severity
                item["severity_count"] += 1
        weather_by_day = {record.date: record for record in weather_records}
        matched = []
        for day, item in sorted(daily.items()):
            weather = weather_by_day.get(day)
            if weather is None:
                continue
            matched.append({
                "date": day.isoformat(), "report_count": item["count"],
                "mean_severity": (item["severity_total"] / item["severity_count"]
                                  if item["severity_count"] else None),
                "minimum_temperature": weather.minimum_temperature,
                "maximum_temperature": weather.maximum_temperature,
                "rain_total": weather.rain_total,
                "wind_speed_9am": weather.wind_speed_9am,
                "wind_speed_3pm": weather.wind_speed_3pm,
                "wind_direction_9am": weather.wind_direction_9am,
                "wind_direction_3pm": weather.wind_direction_3pm,
            })
        metrics = {}
        for weather_field in ("minimum_temperature", "maximum_temperature", "rain_total", "wind_speed_9am", "wind_speed_3pm"):
            metrics[weather_field] = {
                "report_count": self._correlation(matched, "report_count", weather_field),
                "mean_severity": self._correlation(matched, "mean_severity", weather_field),
            }
        return {
            "matched_days": len(matched),
            "report_days": len(daily),
            "unmatched_report_days": max(0, len(daily) - len(matched)),
            "daily": matched,
            "correlations": metrics,
        }

    @staticmethod
    def _correlation(rows: list[dict[str, Any]], left: str, right: str) -> float | None:
        pairs = [(row[left], row[right]) for row in rows if row.get(left) is not None and row.get(right) is not None]
        if len(pairs) < 2:
            return None
        xs, ys = zip(*pairs)
        mean_x, mean_y = sum(xs) / len(xs), sum(ys) / len(ys)
        numerator = sum((x - mean_x) * (y - mean_y) for x, y in pairs)
        denominator = math.sqrt(sum((x - mean_x) ** 2 for x in xs) * sum((y - mean_y) ** 2 for y in ys))
        return numerator / denominator if denominator else None
