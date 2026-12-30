import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from ui.infotooltip import InfoTooltip
from weatherdata import WeatherData


class DataAnalysisFrame(ttk.Frame):
    def __init__(self, parent, controller, data_handler=None):
        super().__init__(parent)
        self.controller = controller
        self.data_handler = data_handler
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
        InfoTooltip(weather_info, text="Compatible with text-formatted weather station reports from https://www.bom.gov.au/climate/data/").pack(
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
        ttk.Button(self.map_options, text="Generate").pack(anchor="w", pady=(12, 0))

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
        if self.map_style.get().startswith("Mapbox"):
            self.mapbox_token_row.pack(fill="x", pady=(10, 0))
        else:
            self.mapbox_token_row.pack_forget()
