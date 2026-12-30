"""Plotly density-map generation."""

from __future__ import annotations

import json
import math
from collections import defaultdict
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

    COMPASS_BEARINGS = {
        "N": 0, "NNE": 22.5, "NE": 45, "ENE": 67.5,
        "E": 90, "ESE": 112.5, "SE": 135, "SSE": 157.5,
        "S": 180, "SSW": 202.5, "SW": 225, "WSW": 247.5,
        "W": 270, "WNW": 292.5, "NW": 315, "NNW": 337.5,
    }

    @classmethod
    def _wind_line_coordinates(cls, rows: list[dict[str, object]]):
        """Return wind source lines whose lengths scale with 9am wind speed."""
        latitudes = []
        longitudes = []
        earth_radius_km = 6371.0088
        for row in rows:
            direction = str(row.get("wind_direction") or "").strip().upper()
            bearing = cls.COMPASS_BEARINGS.get(direction)
            if bearing is None:
                try:
                    bearing = float(direction) % 360
                except ValueError:
                    continue
            try:
                speed = float(row.get("wind_speed"))
                length_km = max(0.25, min(2.5, 0.25 + max(0.0, speed) * 0.05))
            except (TypeError, ValueError):
                length_km = 1.2
            angular_distance = length_km / earth_radius_km
            latitude = math.radians(float(row["latitude"]))
            longitude = math.radians(float(row["longitude"]))
            bearing_radians = math.radians(bearing)
            end_latitude = math.asin(
                math.sin(latitude) * math.cos(angular_distance)
                + math.cos(latitude) * math.sin(angular_distance) * math.cos(bearing_radians)
            )
            end_longitude = longitude + math.atan2(
                math.sin(bearing_radians) * math.sin(angular_distance) * math.cos(latitude),
                math.cos(angular_distance) - math.sin(latitude) * math.sin(end_latitude),
            )
            latitudes.extend((float(row["latitude"]), math.degrees(end_latitude), None))
            longitudes.extend((float(row["longitude"]), math.degrees(end_longitude), None))
        return latitudes, longitudes

    @staticmethod
    def _hover_coordinates(rows: list[dict[str, object]], radius_m: float = 18.0):
        """Separate hover targets for reports sharing the same coordinates."""
        groups = defaultdict(list)
        for index, row in enumerate(rows):
            key = (float(row["latitude"]), float(row["longitude"]))
            groups[key].append(index)
        coordinates = [(float(row["latitude"]), float(row["longitude"])) for row in rows]
        for (latitude, longitude), indexes in groups.items():
            if len(indexes) < 2:
                continue
            for position, index in enumerate(indexes):
                angle = 2 * math.pi * position / len(indexes)
                north_offset = radius_m * math.cos(angle)
                east_offset = radius_m * math.sin(angle)
                shifted_latitude = latitude + north_offset / 111_320
                shifted_longitude = longitude + east_offset / (111_320 * max(0.01, math.cos(math.radians(latitude))))
                coordinates[index] = (shifted_latitude, shifted_longitude)
        return coordinates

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
            lines.append("Wind (9am) " + " ".join(wind_parts))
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
        figure.data[0].update(hoverinfo="skip")
        wind_latitudes, wind_longitudes = self._wind_line_coordinates(frame.to_dict("records"))
        if wind_latitudes:
            figure.add_scattermapbox(
                lat=wind_latitudes,
                lon=wind_longitudes,
                mode="lines",
                line={"width": 2, "color": "#202020"},
                hoverinfo="skip",
                showlegend=False,
                name="Wind direction (9am)",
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
            hoverinfo="skip",
            showlegend=False,
        )
        hover_coordinates = self._hover_coordinates(frame.to_dict("records"))
        figure.add_scattermapbox(
            lat=[coordinate[0] for coordinate in hover_coordinates],
            lon=[coordinate[1] for coordinate in hover_coordinates],
            mode="markers",
            marker={"size": 18, "color": "#32118f", "opacity": 0.01},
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
            "hoverinfo": "skip",
            "radius": HEAT_RADIUS,
            "colorscale": HEAT_COLORSCALE,
            "showscale": False,
        }
        hover_coordinates = HeatmapGenerator._hover_coordinates(rows)
        points = {
            "type": "scattermapbox",
            "lat": [coordinate[0] for coordinate in hover_coordinates],
            "lon": [coordinate[1] for coordinate in hover_coordinates],
            "mode": "markers",
            "marker": {"size": 18, "color": "#32118f", "opacity": 0.01},
            "customdata": [HeatmapGenerator._hover_text(row) for row in rows],
            "hovertemplate": "%{customdata}<extra></extra>",
            "showlegend": False,
        }
        visible_points = {
            "type": "scattermapbox",
            "lat": [float(row["latitude"]) for row in rows],
            "lon": [float(row["longitude"]) for row in rows],
            "mode": "markers",
            "marker": {"size": 7, "color": "#32118f", "opacity": 0.98},
            "hoverinfo": "skip",
            "showlegend": False,
        }
        wind_latitudes, wind_longitudes = HeatmapGenerator._wind_line_coordinates(rows)
        wind_lines = {
            "type": "scattermapbox",
            "lat": wind_latitudes,
            "lon": wind_longitudes,
            "mode": "lines",
            "line": {"width": 2, "color": "#202020"},
            "hoverinfo": "skip",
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
            f'<script>Plotly.newPlot("flymap-map",{json.dumps([trace, *([wind_lines] if wind_latitudes else []), halos, visible_points, points])},{json.dumps(layout)},{json.dumps(config)})</script>'
            + HeatmapGenerator._add_zoom_controls("", center, zoom)
            + '</body></html>'
        )
