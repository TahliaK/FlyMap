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

    def create(
        self,
        rows: list[dict[str, str]],
        html_path: str | Path,
        map_style: str = "open-street-map",
        access_token: str = "",
    ) -> Path:
        destination = Path(html_path)
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_text(
            self.render_html(rows, map_style=map_style, access_token=access_token),
            encoding="utf-8",
        )
        return destination

    def render_html(
        self,
        rows: list[dict[str, str]],
        map_style: str = "open-street-map",
        access_token: str = "",
    ) -> str:
        """Render a map document in memory without writing coordinates to disk."""
        if not rows:
            raise ValueError("There is no map data to plot.")
        if map_style != "open-street-map" and not access_token.strip():
            raise ValueError("Enter a Mapbox access token to use a Mapbox map style.")
        center, zoom = self._view_for_rows(rows)

        try:
            import pandas as pd
            import plotly.express as px
        except ImportError:
            return self._render_cdn_html(rows, center, zoom, map_style, access_token)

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
            mapbox_style=map_style,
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
        mapbox_layout = {"center": center, "zoom": zoom}
        if map_style != "open-street-map" and access_token.strip():
            mapbox_layout["accesstoken"] = access_token.strip()
        figure.update_layout(mapbox=mapbox_layout)
        figure.update_layout(margin={"l": 0, "r": 0, "t": 48, "b": 0})
        return figure.to_html(include_plotlyjs=True, full_html=True)

    @staticmethod
    def _render_cdn_html(
        rows: list[dict[str, str]],
        center: dict[str, float],
        zoom: float,
        map_style: str,
        access_token: str,
    ) -> str:
        """Build a Plotly CDN document without saving its map data."""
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
            "mapbox": {"style": map_style, "center": center, "zoom": zoom},
            "margin": {"l": 0, "r": 0, "t": 48, "b": 0},
        }
        if map_style != "open-street-map" and access_token.strip():
            layout["mapbox"]["accesstoken"] = access_token.strip()
        return (
            '<!doctype html><meta charset="utf-8"><title>FlyMap · Perth demo</title>'
            '<div id="map" style="height:100vh;width:100vw"></div>'
            '<script src="https://cdn.plot.ly/plotly-2.35.2.min.js"></script>'
            f'<script>Plotly.newPlot("map",{json.dumps([trace])},{json.dumps(layout)},{{responsive:true}})</script>'
        )
