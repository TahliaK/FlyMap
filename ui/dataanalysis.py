import threading
import webbrowser
import csv
from datetime import datetime
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from plotter import HeatmapGenerator
from preview import MemoryMapPreview
from analysis import DataAnalyzer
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
        self.data_analyzer = DataAnalyzer()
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
        analysis_controls = ttk.Frame(self.analysis_options)
        analysis_controls.pack(fill="x", anchor="w")
        ttk.Label(analysis_controls, text="Trend interval").pack(side="left")
        self.analysis_granularity = tk.StringVar(value="Monthly")
        ttk.Combobox(analysis_controls, textvariable=self.analysis_granularity, state="readonly",
                     values=("Daily", "Weekly", "Monthly"), width=12).pack(side="left", padx=(8, 16))
        ttk.Button(analysis_controls, text="Run", command=self.generate_analysis).pack(side="left")
        self.save_analysis_button = ttk.Button(analysis_controls, text="Save analysis as CSV…",
                                               command=self.save_analysis_csv, state="disabled")
        self.save_analysis_button.pack(side="left", padx=(10, 0))
        results_shell = ttk.Frame(self.analysis_options)
        results_shell.pack(fill="both", expand=True, pady=(12, 0))
        self.analysis_canvas = tk.Canvas(results_shell, height=320, highlightthickness=0)
        analysis_scrollbar = ttk.Scrollbar(results_shell, orient="vertical", command=self.analysis_canvas.yview)
        self.analysis_canvas.configure(yscrollcommand=analysis_scrollbar.set)
        analysis_scrollbar.pack(side="right", fill="y")
        self.analysis_canvas.pack(side="left", fill="both", expand=True)
        self.analysis_content = ttk.Frame(self.analysis_canvas)
        self._analysis_window = self.analysis_canvas.create_window((0, 0), window=self.analysis_content, anchor="nw")
        self.analysis_content.bind("<Configure>", self._update_analysis_scroll_region)
        self.analysis_canvas.bind("<Configure>", self._resize_analysis_content)
        self.analysis_canvas.bind_all("<MouseWheel>", self._analysis_mousewheel)
        self.analysis_canvas.bind_all("<Button-4>", self._analysis_mousewheel)
        self.analysis_canvas.bind_all("<Button-5>", self._analysis_mousewheel)
        self.analysis_results = ttk.Label(self.analysis_content, text="Choose a report file and date column to begin.",
                                          justify="left", wraplength=650)
        self.analysis_results.pack(anchor="w", fill="x")
        self.weather_heading_row = None
        self.weather_summary = None
        self.weather_table = None
        self.direction_table = None
        self.latest_analysis_csv_rows = []

    def _update_analysis_scroll_region(self, _event=None):
        self.analysis_canvas.configure(scrollregion=self.analysis_canvas.bbox("all"))

    def _resize_analysis_content(self, event):
        self.analysis_canvas.itemconfigure(self._analysis_window, width=event.width)

    def _analysis_mousewheel(self, event):
        widget = event.widget
        while widget is not None:
            if widget in (self.analysis_canvas, self.analysis_content) or widget is self.weather_table:
                if getattr(event, "num", None) == 4:
                    amount = -1
                elif getattr(event, "num", None) == 5:
                    amount = 1
                else:
                    amount = -1 if event.delta > 0 else 1
                self.analysis_canvas.yview_scroll(amount * 3, "units")
                return "break"
            widget = getattr(widget, "master", None)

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

    def generate_analysis(self):
        """Collect UI choices, delegate all calculations, and render summaries."""
        upload_page = self.controller._pages.get("FileUploadFrame")
        if not self.data_handler or not self.data_handler.row_count or not upload_page:
            self.analysis_results.configure(text="Choose a report file first.")
            return
        settings = upload_page.getSettings()
        date_column = settings.get("dateColumn", "")
        if not date_column:
            self.analysis_results.configure(text="Choose a date column on the report page first.")
            return
        try:
            rows = self.data_handler.rows
            trends = self.data_analyzer.report_trends(
                rows, date_column, settings.get("severityColumn", ""), self.analysis_granularity.get()
            )
            weather_records = [record for weather in self.weather_data for record in weather.records]
            association = self.data_analyzer.weather_associations(
                rows, date_column, weather_records, settings.get("severityColumn", "")
            )
        except (TypeError, ValueError, KeyError) as exc:
            self.analysis_results.configure(text=f"Analysis could not be generated: {exc}")
            return

        self.latest_analysis_csv_rows = self.data_analyzer.to_csv_rows(trends, association)
        self.save_analysis_button.configure(state="normal" if self.latest_analysis_csv_rows else "disabled")

        if self.weather_table is not None:
            self.weather_table.destroy()
            self.weather_table = None
        if self.weather_heading_row is not None:
            self.weather_heading_row.destroy()
            self.weather_heading_row = None
        if self.weather_summary is not None:
            self.weather_summary.destroy()
            self.weather_summary = None
        lines = ["REPORTS OVER TIME", f"Dated reports: {trends['dated_reports']} · Missing/invalid dates: {trends['undated_reports']}"]
        if trends["periods"]:
            lines.extend(f"  {item['period']}: {item['count']} reports" +
                         (f" · mean severity {item['mean_severity']:.2f}" if item["mean_severity"] is not None else "")
                         for item in trends["periods"])
        else:
            lines.append("  No usable report dates.")
        lines.append("")
        self.weather_heading_row = ttk.Frame(self.analysis_content)
        ttk.Label(self.weather_heading_row, text="WEATHER ASSOCIATIONS").pack(side="left")
        InfoTooltip(self.weather_heading_row, text="r is the correlation coefficient (−1 to +1). Count r compares the weather measure with daily report counts; Severity r compares it with daily mean severity. Values near zero mean little linear association. Correlation does not establish cause.").pack(side="left", padx=(5, 0))
        self.weather_heading_row.pack(anchor="w", fill="x", pady=(8, 0))
        self.weather_summary = ttk.Label(self.analysis_content,
                                         text=f"Matched weather days: {association['matched_days']} of {association['report_days']} report days",
                                         justify="left")
        self.weather_summary.pack(anchor="w", fill="x")
        if not weather_records:
            lines.append("  Add weather data to compare reports with temperature, wind and rainfall.")
        elif association["matched_days"] < 2:
            lines.append("  At least two matched days are needed to calculate correlations.")
        else:
            self.weather_table = ttk.Frame(self.analysis_content)
            columns = ("Weather measure", "Count r", "Severity r")
            widths = (28, 16, 16)
            for column, (heading, width) in enumerate(zip(columns, widths)):
                ttk.Label(self.weather_table, text=heading, width=width, anchor="center" if column else "w",
                          relief="groove", padding=(5, 4)).grid(row=0, column=column, sticky="ew")
            for field, label in (("minimum_temperature", "Minimum temperature"), ("maximum_temperature", "Maximum temperature"),
                                 ("rain_total", "Rainfall"), ("wind_speed_9am", "9am wind speed"), ("wind_speed_3pm", "3pm wind speed")):
                count_corr = association["correlations"][field]["report_count"]
                severity_corr = association["correlations"][field]["mean_severity"]
                row_index = self.weather_table.grid_size()[1]
                ttk.Label(self.weather_table, text=label, width=widths[0], anchor="w", relief="groove", padding=(5, 3)).grid(row=row_index, column=0, sticky="ew")
                ttk.Label(self.weather_table, text=self._format_correlation(count_corr), width=widths[1], anchor="center", relief="groove", padding=(5, 3)).grid(row=row_index, column=1, sticky="ew")
                ttk.Label(self.weather_table, text=self._format_correlation(severity_corr), width=widths[2], anchor="center", relief="groove", padding=(5, 3)).grid(row=row_index, column=2, sticky="ew")
            for column in range(3):
                self.weather_table.columnconfigure(column, weight=1)
            self.weather_table.pack(anchor="w", fill="x", pady=(4, 0))
            lines.append("Correlations describe associations and do not establish cause.")
        self.analysis_results.configure(text="\n".join(lines))
        self._update_analysis_scroll_region()

    @staticmethod
    def _format_correlation(value):
        return "n/a" if value is None else f"{value:+.2f}"

    def save_analysis_csv(self):
        if not self.latest_analysis_csv_rows:
            return
        path = filedialog.asksaveasfilename(
            parent=self, title="Save analysis as CSV", defaultextension=".csv",
            filetypes=(("CSV files", "*.csv"), ("All files", "*.*")),
        )
        if not path:
            return
        fieldnames = list(dict.fromkeys(key for row in self.latest_analysis_csv_rows for key in row))
        try:
            with open(path, "w", newline="", encoding="utf-8-sig") as output_file:
                writer = csv.DictWriter(output_file, fieldnames=fieldnames, extrasaction="ignore")
                writer.writeheader()
                writer.writerows(self.latest_analysis_csv_rows)
        except OSError as exc:
            messagebox.showerror("Could not save analysis", str(exc), parent=self)
            return
        self.analysis_results.configure(text=f"{self.analysis_results.cget('text')}\nSaved analysis: {Path(path).name}")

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
