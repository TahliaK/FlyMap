"""Plotly density-map generation."""

from __future__ import annotations

import json
import math
from pathlib import Path

HEAT_RADIUS = 22
HEAT_COLORSCALE = [
    [0.0, "rgba(35,85,255,0.18)"],
    [0.15, "rgba(0,190,255,0.62)"],
    [0.4, "rgba(0,210,135,0.78)"],
    [0.7, "rgba(255,224,0,0.9)"],
    [1.0, "rgba(255,48,42,0.98)"],
]


class HeatmapGenerator:
    """Creates an interactive Plotly density map as a standalone HTML file."""

    @staticmethod
    def _hover_text(row: dict[str, object]) -> str:
        def present(value: object) -> bool:
            if value is None or value == "":
                return False
            try:
                return not math.isnan(float(value))
            except (TypeError, ValueError):
                return True

        date_label = row.get("report_date") or row.get("record_id", "")
        lines = [f"{date_label} - Severity {row.get('severity', '')}"]
        minimum = row.get("minimum_temperature")
        maximum = row.get("maximum_temperature")
        if present(minimum) or present(maximum):
            def temperature(value: object) -> str:
                if not present(value):
                    return "—"
                return f"{float(value):g}"

            lines.append(f"Min {temperature(minimum)}°C Max {temperature(maximum)}°C")
        wind_speed = row.get("wind_speed")
        wind_direction = row.get("wind_direction")
        if present(wind_speed) or present(wind_direction):
            wind_parts = []
            if present(wind_speed):
                wind_parts.append(f"{float(wind_speed):.1f} km/h")
            if present(wind_direction):
                wind_parts.append(str(wind_direction))
            lines.append("Wind " + " ".join(wind_parts))
        return "<br>".join(lines)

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
        title: str = "Reports by location",
    ) -> Path:
        destination = Path(html_path)
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_text(
            self.render_html(rows, map_style=map_style, access_token=access_token, title=title),
            encoding="utf-8",
        )
        return destination

    def render_html(
        self,
        rows: list[dict[str, str]],
        map_style: str = "open-street-map",
        access_token: str = "",
        title: str = "Reports by location",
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
            return self._render_cdn_html(rows, center, zoom, map_style, access_token, title)

        frame = pd.DataFrame(rows)
        frame["latitude"] = pd.to_numeric(frame["latitude"])
        frame["longitude"] = pd.to_numeric(frame["longitude"])
        frame["severity"] = pd.to_numeric(frame["severity"], errors="coerce").fillna(1)
        if "report_date" in frame.columns:
            report_dates = frame["report_date"].fillna("").astype(str)
            frame["map_label"] = report_dates.where(report_dates.str.strip().ne(""), frame["record_id"])
        else:
            frame["map_label"] = frame["record_id"]
        frame["hover_text"] = [
            self._hover_text(row.to_dict()) for _, row in frame.iterrows()
        ]
        figure = px.density_mapbox(
            frame,
            lat="latitude",
            lon="longitude",
            z="severity",
            radius=HEAT_RADIUS,
            mapbox_style=map_style,
            color_continuous_scale=HEAT_COLORSCALE,
            title=title,
            hover_data={"hover_text": True, "latitude": False, "longitude": False},
        )
        figure.add_scattermapbox(
            lat=frame["latitude"],
            lon=frame["longitude"],
            mode="markers",
            marker={"size": 12, "color": "#ffffff", "opacity": 0.98},
            hoverinfo="skip",
            showlegend=False,
        )
        figure.add_scattermapbox(
            lat=frame["latitude"],
            lon=frame["longitude"],
            mode="markers",
            marker={"size": 7, "color": "#32118f", "opacity": 0.98},
            customdata=frame["hover_text"],
            hovertemplate="%{customdata}<extra></extra>",
            name="Reports",
            showlegend=False,
        )
        mapbox_layout = {"center": center, "zoom": zoom}
        if map_style != "open-street-map" and access_token.strip():
            mapbox_layout["accesstoken"] = access_token.strip()
        figure.update_layout(mapbox=mapbox_layout)
        figure.update_layout(margin={"l": 0, "r": 0, "t": 48, "b": 0})
        html = figure.to_html(
            include_plotlyjs=True,
            full_html=True,
            div_id="flymap-map",
            config={
                "responsive": True,
                "modeBarButtonsToRemove": [
                    "zoomInMapbox", "zoomOutMapbox", "resetViewMapbox",
                    "zoomInMap", "zoomOutMap", "resetViewMap",
                ],
            },
        )
        return self._add_zoom_controls(html, center, zoom)

    @staticmethod
    def _add_zoom_controls(html: str, center: dict[str, float], zoom: float) -> str:
        """Add explicit map zoom buttons that work independently of Plotly's modebar."""
        controls = f"""
<style>
  .flymap-zoom-controls {{ position: fixed; z-index: 10000; left: 14px; top: 64px;
    display: flex; flex-direction: column; gap: 6px; }}
  .flymap-zoom-controls button {{ width: 42px; height: 42px; border: 1px solid #aaa;
    border-radius: 5px; background: #fff; color: #222; font: 700 25px/1 sans-serif;
    box-shadow: 0 1px 5px #0004; cursor: pointer; }}
  .flymap-zoom-controls button:hover {{ background: #f0f0f0; }}
  .flymap-zoom-controls button:focus-visible {{ outline: 3px solid #2868c7; outline-offset: 2px; }}
</style>
<nav class="flymap-zoom-controls" aria-label="Map zoom controls">
  <button type="button" id="flymap-zoom-in" aria-label="Zoom in" title="Zoom in">+</button>
  <button type="button" id="flymap-zoom-out" aria-label="Zoom out" title="Zoom out">−</button>
  <button type="button" id="flymap-reset-view" aria-label="Reset map view" title="Reset map view">⌂</button>
</nav>
<script>
(() => {{
  const initialCenter = {json.dumps(center)};
  const initialZoom = {json.dumps(zoom)};
  const maxZoom = 22;
  const map = document.getElementById('flymap-map') || document.querySelector('.plotly-graph-div');
  if (!map) return;
  let zoom = initialZoom;
  const currentZoom = () => {{
    const rendered = Number(map._fullLayout?.mapbox?.zoom);
    return Number.isFinite(rendered) ? rendered : zoom;
  }};
  document.getElementById('flymap-zoom-in').addEventListener('click', () => {{
    zoom = Math.min(maxZoom, currentZoom() + 1);
    Plotly.relayout(map, {{'mapbox.zoom': zoom}});
  }});
  document.getElementById('flymap-zoom-out').addEventListener('click', () => {{
    zoom = Math.max(0, currentZoom() - 1);
    Plotly.relayout(map, {{'mapbox.zoom': zoom}});
  }});
  document.getElementById('flymap-reset-view').addEventListener('click', () => {{
    zoom = initialZoom;
    Plotly.relayout(map, {{'mapbox.center': initialCenter, 'mapbox.zoom': initialZoom}});
  }});
}})();
</script>
"""
        if "</body>" in html:
            return html.replace("</body>", controls + "</body>", 1)
        if "</html>" in html:
            return html.replace("</html>", controls + "</html>", 1)
        return html + controls

    @staticmethod
    def _render_cdn_html(
        rows: list[dict[str, str]],
        center: dict[str, float],
        zoom: float,
        map_style: str,
        access_token: str,
        title: str,
    ) -> str:
        """Build a Plotly CDN document without saving its map data."""
        trace = {
            "type": "densitymapbox",
            "lat": [float(row["latitude"]) for row in rows],
            "lon": [float(row["longitude"]) for row in rows],
            "z": [float(row["severity"]) for row in rows],
            "text": [HeatmapGenerator._hover_text(row) for row in rows],
            "hovertemplate": "%{text}<extra></extra>",
            "radius": HEAT_RADIUS,
            "colorscale": HEAT_COLORSCALE,
            "showscale": False,
        }
        points = {
            "type": "scattermapbox",
            "lat": [float(row["latitude"]) for row in rows],
            "lon": [float(row["longitude"]) for row in rows],
            "mode": "markers",
            "marker": {"size": 7, "color": "#32118f", "opacity": 0.98},
            "customdata": [HeatmapGenerator._hover_text(row) for row in rows],
            "hovertemplate": "%{customdata}<extra></extra>",
            "showlegend": False,
        }
        halos = {
            "type": "scattermapbox",
            "lat": [float(row["latitude"]) for row in rows],
            "lon": [float(row["longitude"]) for row in rows],
            "mode": "markers",
            "marker": {"size": 12, "color": "#ffffff", "opacity": 0.98},
            "hoverinfo": "skip",
            "showlegend": False,
        }
        layout = {
            "title": title,
            "mapbox": {"style": map_style, "center": center, "zoom": zoom},
            "margin": {"l": 0, "r": 0, "t": 48, "b": 0},
        }
        if map_style != "open-street-map" and access_token.strip():
            layout["mapbox"]["accesstoken"] = access_token.strip()
        config = {
            "responsive": True,
            "modeBarButtonsToRemove": [
                "zoomInMapbox", "zoomOutMapbox", "resetViewMapbox",
                "zoomInMap", "zoomOutMap", "resetViewMap",
            ],
        }
        return (
            '<!doctype html><html><head><meta charset="utf-8"><title>FlyMap · Reports by location</title>'
            '<style>html,body{margin:0;width:100%;height:100%;overflow:hidden}</style></head><body>'
            '<div id="flymap-map" style="height:100vh;width:100vw"></div>'
            '<script src="https://cdn.plot.ly/plotly-2.35.2.min.js"></script>'
            f'<script>Plotly.newPlot("flymap-map",{json.dumps([trace, halos, points])},{json.dumps(layout)},{json.dumps(config)})</script>'
            + HeatmapGenerator._add_zoom_controls("", center, zoom)
            + '</body></html>'
        )
