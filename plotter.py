"""Plotly density-map generation."""

from __future__ import annotations

import json
import math
from pathlib import Path


class HeatmapGenerator:
    """Creates an interactive Plotly density map as a standalone HTML file."""

    @staticmethod
    def _view_for_rows(rows: list[dict[str, str]]) -> tuple[dict[str, float], float]:
        """Calculate a useful initial center and zoom from coordinate bounds."""
        latitudes = [float(row["latitude"]) for row in rows]
        longitudes = [float(row["longitude"]) for row in rows]
        south, north = min(latitudes), max(latitudes)
        west, east = min(longitudes), max(longitudes)
        center = {"lat": (south + north) / 2, "lon": (west + east) / 2}

        # Estimate the zoom for a typical 1000 x 700 map viewport. Use the
        # limiting dimension so the complete data bounds remain visible.
        def mercator_y(latitude: float) -> float:
            latitude = max(-85.0, min(85.0, latitude))
            radians = math.radians(latitude)
            return (1 - math.asinh(math.tan(radians)) / math.pi) / 2

        longitude_fraction = max((east - west) / 360, 1e-6)
        latitude_fraction = max(abs(mercator_y(north) - mercator_y(south)), 1e-6)
        zoom = min(math.log2(1000 / (512 * longitude_fraction)), math.log2(700 / (512 * latitude_fraction))) - 0.55
        return center, max(1.0, min(16.0, zoom))

    def create(self, rows: list[dict[str, str]], html_path: str | Path) -> Path:
        if not rows:
            raise ValueError("There is no map data to plot.")
        destination = Path(html_path)
        destination.parent.mkdir(parents=True, exist_ok=True)
        center, zoom = self._view_for_rows(rows)

        try:
            import pandas as pd
            import plotly.express as px
        except ImportError:
            self._write_cdn_html(rows, destination, center, zoom)
            return destination

        frame = pd.DataFrame(rows)
        frame["latitude"] = pd.to_numeric(frame["latitude"])
        frame["longitude"] = pd.to_numeric(frame["longitude"])
        frame["severity"] = pd.to_numeric(frame["severity"], errors="coerce").fillna(1)
        figure = px.density_mapbox(
            frame,
            lat="latitude",
            lon="longitude",
            z="severity",
            radius=14,
            mapbox_style="open-street-map",
            color_continuous_scale=[
                [0.0, "rgba(49,54,149,0)"],
                [0.25, "rgba(69,117,180,0.28)"],
                [0.5, "rgba(65,182,196,0.52)"],
                [0.75, "rgba(253,174,97,0.78)"],
                [1.0, "rgba(215,48,39,0.95)"],
            ],
            title="Reports by location",
            hover_data={"record_id": True, "severity": True, "latitude": False, "longitude": False},
        )
        figure.update_layout(mapbox={"center": center, "zoom": zoom})
        figure.update_layout(margin={"l": 0, "r": 0, "t": 48, "b": 0})
        figure.write_html(destination, include_plotlyjs=True, full_html=True)
        return destination

    @staticmethod
    def _write_cdn_html(
        rows: list[dict[str, str]], destination: Path, center: dict[str, float], zoom: float
    ) -> None:
        """Fallback for environments that cannot install the local Plotly package."""
        trace = {
            "type": "densitymapbox",
            "lat": [float(row["latitude"]) for row in rows],
            "lon": [float(row["longitude"]) for row in rows],
            "z": [float(row["severity"]) for row in rows],
            "text": [f"{row['record_id']} · severity {row['severity']}" for row in rows],
            "hovertemplate": "%{text}<extra></extra>",
            "radius": 14,
            "colorscale": [
                [0.0, "rgba(49,54,149,0)"],
                [0.25, "rgba(69,117,180,0.28)"],
                [0.5, "rgba(65,182,196,0.52)"],
                [0.75, "rgba(253,174,97,0.78)"],
                [1.0, "rgba(215,48,39,0.95)"],
            ],
            "showscale": False,
        }
        layout = {
            "title": "Reports by location",
            "mapbox": {"style": "open-street-map", "center": center, "zoom": zoom},
            "margin": {"l": 0, "r": 0, "t": 48, "b": 0},
        }
        destination.write_text(
            '<!doctype html><meta charset="utf-8"><title>FlyMap · Perth demo</title>'
            '<div id="map" style="height:100vh;width:100vw"></div>'
            '<script src="https://cdn.plot.ly/plotly-2.35.2.min.js"></script>'
            f'<script>Plotly.newPlot("map",{json.dumps([trace])},{json.dumps(layout)},{{responsive:true}})</script>',
            encoding="utf-8",
        )
