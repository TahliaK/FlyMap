import threading
import webbrowser
from datetime import datetime
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from plotter import HeatmapGenerator
from preview import MemoryMapPreview
from ui.infotooltip import InfoTooltip
from weatherdata import WeatherData


class DataAnalysisFrame(ttk.Frame):
    def __init__(self, parent, controller, data_handler=None):
        super().__init__(parent)
        self.controller = controller
        self.data_handler = data_handler
        self.heatmap_generator = HeatmapGenerator()
        self.preview_server = MemoryMapPreview()
        self.weather_files = []
        self.weather_data = []
        self.map_style = tk.StringVar(value="OpenStreetMap")
        self.mapbox_access_token = tk.StringVar()

        outer = ttk.Frame(self, padding=24)
        outer.pack(fill="both", expand=True)
        ttk.Label(outer, text="Data analysis", font=("Arial", 14)).pack(anchor="w", pady=(20, 16))

        self.weather_button = ttk.Button(outer, text="Add weather data", command=self.display_weather_options)
        self.weather_button.pack(
            anchor="w", pady=5
        )
        self.weather_options = ttk.LabelFrame(outer, text="Weather data", padding=12)
        weather_info = ttk.Frame(self.weather_options)
        weather_info.pack(fill="x", pady=(0, 10))
        ttk.Label(weather_info, text="Weather data files").pack(side="left")
        InfoTooltip(weather_info, text="Compatible with text-formatted weather station reports from https://www.bom.gov.au/climate/data/\nCurrently only supports one weather station for each time period").pack(
            side="left", padx=(4, 0)
        )
        weather_file_row = ttk.Frame(self.weather_options)
        weather_file_row.pack(fill="x")
        ttk.Button(weather_file_row, text="Choose CSV files…", command=self._choose_weather_files).pack(
            side="left"
        )
        self.weather_file_label = ttk.Label(weather_file_row, text="No files selected", wraplength=500)
        self.weather_file_label.pack(side="left", padx=10)
        self.weather_status_label = ttk.Label(self.weather_options, text="")
        self.weather_status_label.pack(anchor="w", pady=(8, 0))

        self.map_button = ttk.Button(outer, text="Create heatmap", command=self.display_map_options)
        self.map_button.pack(
            anchor="w", pady=5
        )
        self.map_options = ttk.LabelFrame(outer, text="Heatmap options", padding=12)
        ttk.Label(self.map_options, text="Map style").pack(anchor="w", pady=(0, 5))
        self.map_style_picker = ttk.Combobox(
            self.map_options,
            textvariable=self.map_style,
            state="readonly",
            values=(
                "OpenStreetMap", "Mapbox Streets", "Mapbox Outdoors", "Mapbox Light",
                "Mapbox Dark", "Mapbox Satellite",
            ),
            width=28,
        )
        self.map_style_picker.pack(anchor="w")
        self.map_style_picker.bind("<<ComboboxSelected>>", self._update_mapbox_token_visibility)
        self.mapbox_token_row = ttk.Frame(self.map_options)
        ttk.Label(self.mapbox_token_row, text="Mapbox access token").pack(side="left")
        ttk.Entry(self.mapbox_token_row, textvariable=self.mapbox_access_token, show="•", width=40).pack(
            side="left", padx=8
        )
        self.map_status = ttk.Label(self.map_options, text="")
        self.map_status.pack(anchor="w", pady=(8, 0))
        ttk.Button(self.map_options, text="Generate", command=self.generate_heatmap).pack(anchor="w", pady=(12, 0))

        self.analysis_button = ttk.Button(outer, text="Generate analysis", command=self.display_analysis)
        self.analysis_button.pack(
            anchor="w", pady=5
        )
        self.analysis_options = ttk.LabelFrame(outer, text="Analysis", padding=12)
        ttk.Label(self.analysis_options, text="Analysis options will appear here.").pack(anchor="w")

    def display_weather_options(self):
        self._toggle_options(self.weather_options, before=self.map_button)

    def display_map_options(self):
        geo_page = self.controller._pages.get("GeoOptionsFrame")
        if geo_page and hasattr(geo_page, "mapbox_access_token"):
            self.mapbox_access_token.set(geo_page.mapbox_access_token.get())
        self._toggle_options(self.map_options, before=self.analysis_button)
        self._update_mapbox_token_visibility()

    def display_analysis(self):
        self._toggle_options(self.analysis_options)

    def _toggle_options(self, frame, before=None):
        if frame.winfo_manager():
            frame.pack_forget()
        else:
            frame.pack(fill="x", pady=(4, 10), before=before)

    def _choose_weather_files(self):
        paths = filedialog.askopenfilenames(
            parent=self,
            title="Choose weather data files",
            filetypes=(("CSV files", "*.csv"), ("All files", "*.*")),
        )
        if paths:
            try:
                loaded_weather = [WeatherData(path) for path in paths]
            except (OSError, ValueError) as exc:
                messagebox.showerror("Weather data could not be loaded", str(exc), parent=self)
                self.weather_status_label.configure(text=f"Load failed: {exc}")
                return

            records = [record for weather in loaded_weather for record in weather.records]
            earliest = min(record.date for record in records)
            latest = max(record.date for record in records)
            self.weather_files = list(paths)
            self.weather_data = loaded_weather
            names = ", ".join(path.rsplit("/", 1)[-1] for path in paths)
            self.weather_file_label.configure(text=names)
            self.weather_status_label.configure(
                text=(f"Loaded {len(records)} days of weather data "
                      f"({earliest:%d %b %Y} – {latest:%d %b %Y}).")
            )

    def _update_mapbox_token_visibility(self, _event=None):
        geo_page = self.controller._pages.get("GeoOptionsFrame")
        mapbox_geocoding = geo_page and geo_page.location_mode.get() == "Geocode an address column" and geo_page.geocoder.get() == "Mapbox"
        if self.map_style.get().startswith("Mapbox") or mapbox_geocoding:
            self.mapbox_token_row.pack(fill="x", pady=(10, 0))
        else:
            self.mapbox_token_row.pack_forget()

    def generate_heatmap(self):
        if not self.data_handler or not self.data_handler.row_count:
            messagebox.showinfo("Select a file", "Choose a report file first.", parent=self)
            return
        geo_page = self.controller._pages.get("GeoOptionsFrame")
        upload_page = self.controller._pages.get("FileUploadFrame")
        if not geo_page or not upload_page:
            messagebox.showerror("Heatmap unavailable", "Location and report options are not available.", parent=self)
            return
        geo = geo_page.getSettings()
        upload = upload_page.getSettings()
        if (
            geo["locationMode"] == "Geocode an address column"
            and not geo_page._lookup_is_current()
        ):
            messagebox.showinfo(
                "Look up addresses first",
                "Complete the address lookup on the location page before creating the heatmap.",
                parent=self,
            )
            return
        token = self.mapbox_access_token.get().strip() or geo.get("mapboxAccessToken", "").strip()
        options = {
            "geo": geo,
            "geocoded_locations": list(geo_page.generated_locations),
            "severity": upload.get("severityColumn", ""),
            "date_column": upload.get("dateColumn", ""),
            "filter_dates": upload.get("useDateFilter", False),
            "start": upload.get("dateFrom", "") if upload.get("useDateFilter") else "",
            "end": upload.get("dateTo", "") if upload.get("useDateFilter") else "",
            "token": token,
            "style": self._selected_map_style(),
        }
        self.map_status.configure(text="Preparing heatmap…")
        threading.Thread(target=self._generate_heatmap_worker, args=(options,), daemon=True).start()

    def _generate_heatmap_worker(self, options):
        try:
            source_rows = self.data_handler.rows
            if options["filter_dates"]:
                source_rows = self.data_handler.filter_rows_by_date(
                    source_rows, options["date_column"], options["start"], options["end"]
                )
            if not source_rows:
                raise ValueError("No rows match the selected date range.")
            geo = options["geo"]
            if geo["locationMode"] == "Use latitude / longitude columns":
                rows = self.data_handler.get_coordinate_data(
                    geo["latitudeColumn"], geo["longitudeColumn"], options["severity"],
                    rows=source_rows, date_column=options["date_column"] or None,
                )
            else:
                # The address lookup already applies the active date filter;
                # these coordinates correspond only to the filtered source rows.
                rows = [dict(location) for location in options["geocoded_locations"]]
                if not rows:
                    raise ValueError("No looked-up locations are available for the selected date range.")
            self._attach_weather(rows)
            title = "Reports by location"
            if options["filter_dates"] and options["date_column"]:
                title += f" — FROM {options['start']} TO {options['end']}"
            if geo["locationMode"] == "Geocode an address column" and geo["geocoder"] == "Mapbox":
                html = self.heatmap_generator.render_html(rows, map_style=options["style"], access_token=options["token"], title=title)
                url = self.preview_server.open(html)
                self.after(0, lambda: self._heatmap_ready(len(rows), preview_url=url))
                return
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
            map_name = f"perth_heatmap_{timestamp}.html" if geo["locationMode"] == "Geocode an address column" else "perth_heatmap.html"
            data_name = f"map_data_{timestamp}.csv" if geo["locationMode"] == "Geocode an address column" else "map_data.csv"
            data_path = self.data_handler.file_handler.write_csv(rows, self.data_handler.file_handler.output_path(data_name))
            map_path = self.heatmap_generator.create(rows, self.data_handler.file_handler.output_path(map_name), map_style=options["style"], access_token=options["token"], title=title)
            self.after(0, lambda: self._heatmap_ready(len(rows), data_path=data_path, map_path=map_path))
        except Exception as exc:
            self.after(0, lambda error=str(exc): self._heatmap_failed(error))

    def _attach_weather(self, rows):
        """Add matching daily weather to mapped rows using the report date."""
        weather_by_date = {
            record.date: record
            for weather_file in self.weather_data
            for record in weather_file.records
        }
        if not weather_by_date:
            return
        for row in rows:
            report_date = row.get("report_date", "").strip()
            if not report_date:
                continue
            try:
                day = datetime.strptime(report_date, "%d %b %y").date()
            except ValueError:
                continue
            weather = weather_by_date.get(day)
            if weather is None:
                continue
            row["minimum_temperature"] = weather.minimum_temperature
            row["maximum_temperature"] = weather.maximum_temperature
            row["wind_direction"] = weather.wind_direction_9am
            row["wind_speed"] = weather.wind_speed_9am

    def _selected_map_style(self):
        return {
            "OpenStreetMap": "open-street-map", "Mapbox Streets": "streets",
            "Mapbox Outdoors": "outdoors", "Mapbox Light": "light",
            "Mapbox Dark": "dark", "Mapbox Satellite": "satellite",
        }[self.map_style.get()]

    def _heatmap_ready(self, count, data_path=None, map_path=None, preview_url=None):
        if preview_url:
            webbrowser.open(preview_url)
            self.map_status.configure(text=f"Previewing {count} Mapbox locations in memory.")
        else:
            preview_url = self.preview_server.open_file(map_path)
            webbrowser.open(preview_url)
            self.map_status.configure(text=f"Mapped {count} records. Data: {Path(data_path).name}; map: {Path(map_path).name}.")

    def _heatmap_failed(self, error):
        self.map_status.configure(text="Heatmap creation failed.")
        messagebox.showerror("Could not create heatmap", error, parent=self)
