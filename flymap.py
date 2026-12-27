"""Tkinter desktop interface for the FlyMap heatmap demo."""

from __future__ import annotations

import webbrowser
import threading
from datetime import datetime
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from data import DataHandler
from file import FileHandler
from plotter import HeatmapGenerator
from location import LocationGenerator
from preview import MemoryMapPreview


class FlyMapApp(tk.Tk):
    """Coordinates file selection, data preparation, plotting, and status UI."""

    ALL_MAP_STYLES = (
        "OpenStreetMap", "Mapbox Streets", "Mapbox Outdoors", "Mapbox Light", "Mapbox Dark", "Mapbox Satellite"
    )
    MAPBOX_STYLES = ("Mapbox Streets", "Mapbox Outdoors", "Mapbox Light", "Mapbox Dark", "Mapbox Satellite")

    ERROR_DIALOG_MAX_CHARS = 600

    COUNTRY_CODES = {
        "Australia": "AU",
        "United States": "US",
        "Canada": "CA",
        "United Kingdom": "GB",
        "New Zealand": "NZ",
    }
    STATES_BY_COUNTRY = {
        "Australia": (
            "Western Australia", "New South Wales", "Victoria", "Queensland",
            "South Australia", "Tasmania", "Northern Territory", "Australian Capital Territory",
        ),
        "United States": ("Washington", "Oregon", "California", "New York", "Texas", "Florida", "Other"),
        "Canada": ("Ontario", "Quebec", "British Columbia", "Alberta", "Manitoba", "Other"),
        "United Kingdom": ("England", "Scotland", "Wales", "Northern Ireland"),
        "New Zealand": ("Auckland", "Wellington", "Canterbury", "Otago", "Other"),
    }

    def __init__(self) -> None:
        super().__init__()
        self.file_handler = FileHandler()
        self.data_handler = DataHandler(self.file_handler)
        self.heatmap_generator = HeatmapGenerator()
        self.preview_server = MemoryMapPreview()
        self.selected_path: Path | None = None

        self.title("FlyMap · Perth heatmap demo")
        self.geometry("820x700")
        self.minsize(720, 600)
        self.column = tk.StringVar()
        self.map_style = tk.StringVar(value="OpenStreetMap")
        self.access_token = tk.StringVar()
        self.location_mode = tk.StringVar()
        self.geocoder_method = tk.StringVar(value="Mapbox")
        self.nominatim_domain = tk.StringVar()
        self.state = tk.StringVar(value="Western Australia")
        self.country = tk.StringVar(value="Australia")
        self.filter_date_column = tk.StringVar()
        self.filter_start_date = tk.StringVar()
        self.filter_end_date = tk.StringVar()
        self.nominatim_estimate = tk.StringVar(value="")
        self.status = tk.StringVar(value="Choose a CSV or TSV file to begin.")
        self.protocol("WM_DELETE_WINDOW", self.close)
        self._load_saved_settings()
        self._build_interface()

    def _load_saved_settings(self) -> None:
        try:
            settings = self.file_handler.load_settings()
        except ValueError as exc:
            self.status.set(str(exc))
            return
        self.access_token.set(settings.get("mapbox_access_token", ""))
        self.nominatim_domain.set(settings.get("nominatim_domain", ""))

    def _build_interface(self) -> None:
        shell = ttk.Frame(self)
        shell.pack(fill="both", expand=True)
        self.canvas = tk.Canvas(shell, highlightthickness=0, borderwidth=0)
        scrollbar = ttk.Scrollbar(shell, orient="vertical", command=self.canvas.yview)
        self.canvas.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side="right", fill="y")
        self.canvas.pack(side="left", fill="both", expand=True)
        outer = ttk.Frame(self.canvas, padding=24)
        self._canvas_window = self.canvas.create_window((0, 0), window=outer, anchor="nw")
        outer.bind("<Configure>", self._update_scroll_region)
        self.canvas.bind("<Configure>", self._resize_scroll_content)
        self.bind_all("<MouseWheel>", self._on_mousewheel)
        self.bind_all("<Button-4>", self._on_mousewheel)
        self.bind_all("<Button-5>", self._on_mousewheel)
        ttk.Label(outer, text="Report location heatmap", font=("TkDefaultFont", 19, "bold")).pack(anchor="w")
        ttk.Label(
            outer,
            text="Load a report export and map its existing coordinates or look up its addresses.",
            wraplength=620,
        ).pack(anchor="w", pady=(6, 20))

        file_row = ttk.Frame(outer)
        file_row.pack(fill="x", pady=5)
        ttk.Button(file_row, text="Choose CSV / TSV…", command=self.choose_file).pack(side="left")
        self.file_label = ttk.Label(file_row, text="No file selected", wraplength=480)
        self.file_label.pack(side="left", padx=12)

        ttk.Label(outer, text="Severity column (used to weight the heatmap)").pack(anchor="w", pady=(18, 5))
        self.column_picker = ttk.Combobox(outer, textvariable=self.column, state="readonly", width=55)
        self.column_picker.pack(anchor="w")

        self.date_filter_frame = ttk.LabelFrame(outer, text="Optional date range (YYYY-MM-DD)", padding=(10, 7))
        self.date_filter_frame.pack(fill="x", pady=(12, 0))
        date_column_row = ttk.Frame(self.date_filter_frame)
        date_column_row.pack(fill="x")
        ttk.Label(date_column_row, text="Date column").pack(side="left")
        self.date_column_picker = ttk.Combobox(
            date_column_row, textvariable=self.filter_date_column, state="readonly", width=36
        )
        self.date_column_picker.pack(side="left", padx=(8, 0), fill="x", expand=True)
        date_bounds_row = ttk.Frame(self.date_filter_frame)
        date_bounds_row.pack(fill="x", pady=(8, 0))
        ttk.Label(date_bounds_row, text="FROM").grid(row=0, column=0, sticky="w")
        self.start_date_entry = ttk.Entry(date_bounds_row, textvariable=self.filter_start_date, width=16)
        self.start_date_entry.grid(row=0, column=1, sticky="w", padx=(8, 28))
        ttk.Label(date_bounds_row, text="TO").grid(row=0, column=2, sticky="w")
        self.end_date_entry = ttk.Entry(date_bounds_row, textvariable=self.filter_end_date, width=16)
        self.end_date_entry.grid(row=0, column=3, sticky="w", padx=(8, 0))
        ttk.Button(date_bounds_row, text="Clear dates", command=self.clear_date_filter).grid(
            row=0, column=4, sticky="w", padx=(20, 0)
        )
        self.date_filter_note = ttk.Label(
            self.date_filter_frame,
            text="Both dates are inclusive. Leave either bound blank to keep that side open.",
            foreground="#555",
        )
        self.date_filter_note.pack(anchor="w", pady=(4, 0))

        ttk.Label(outer, text="Location source").pack(anchor="w", pady=(14, 5))
        self.location_mode_picker = ttk.Combobox(
            outer, textvariable=self.location_mode, state="readonly", width=34,
            values=("Use latitude / longitude columns", "Geocode an address column"),
        )
        self.location_mode_picker.pack(anchor="w")

        self.location_options = ttk.Frame(outer)
        self.location_options.pack(fill="x")

        coordinate_row = ttk.Frame(self.location_options)
        self.coordinate_row = coordinate_row
        ttk.Label(coordinate_row, text="Latitude column").pack(side="left")
        self.latitude_picker = ttk.Combobox(coordinate_row, state="readonly", width=26)
        self.latitude_picker.pack(side="left", padx=(8, 18))
        ttk.Label(coordinate_row, text="Longitude column").pack(side="left")
        self.longitude_picker = ttk.Combobox(coordinate_row, state="readonly", width=26)
        self.longitude_picker.pack(side="left", padx=8)

        address_row = ttk.Frame(self.location_options)
        self.address_row = address_row
        ttk.Label(address_row, text="Address column").pack(side="left")
        self.address_picker = ttk.Combobox(address_row, state="readonly", width=50)
        self.address_picker.pack(side="left", padx=8)

        self.geography_row = ttk.Frame(self.location_options)
        ttk.Label(self.geography_row, text="State / region").pack(side="left")
        self.state_picker = ttk.Combobox(self.geography_row, textvariable=self.state, width=30)
        self.state_picker.pack(side="left", padx=(8, 18))
        ttk.Label(self.geography_row, text="Country").pack(side="left")
        self.country_picker = ttk.Combobox(
            self.geography_row,
            textvariable=self.country,
            state="readonly",
            values=tuple(self.COUNTRY_CODES),
            width=22,
        )
        self.country_picker.pack(side="left", padx=8)
        self.country_picker.bind("<<ComboboxSelected>>", self._country_changed)
        self.country_picker.set(self.country.get())
        self.state_picker["values"] = self.STATES_BY_COUNTRY[self.country.get()]

        geocoder_row = ttk.Frame(self.location_options)
        self.geocoder_row = geocoder_row
        ttk.Label(geocoder_row, text="Address lookup method").pack(side="left")
        self.geocoder_picker = ttk.Combobox(
            geocoder_row, textvariable=self.geocoder_method, state="readonly",
            values=("Mapbox", "Nominatim"), width=16,
        )
        self.geocoder_picker.pack(side="left", padx=8)
        self.geocoder_picker.bind("<<ComboboxSelected>>", self._on_geocoder_changed)

        self.nominatim_row = ttk.Frame(self.location_options)
        nominatim_field_row = ttk.Frame(self.nominatim_row)
        nominatim_field_row.pack(fill="x")
        ttk.Label(nominatim_field_row, text="Nominatim domain").pack(side="left")
        ttk.Entry(nominatim_field_row, textvariable=self.nominatim_domain, width=40).pack(side="left", padx=8)
        ttk.Label(
            self.nominatim_row,
            text="Nominatim saves the map for faster display later. Limit: 1 address per second; FlyMap waits 1.1 seconds between requests.",
            foreground="#555",
            wraplength=720,
            justify="left",
        ).pack(anchor="w", fill="x", pady=(4, 0))
        ttk.Label(
            self.nominatim_row,
            textvariable=self.nominatim_estimate,
            foreground="#555",
            wraplength=720,
            justify="left",
        ).pack(anchor="w", fill="x", pady=(3, 0))

        self.mapbox_info_row = ttk.Frame(self.location_options)
        ttk.Label(
            self.mapbox_info_row,
            text="Mapbox geocoded data cannot be saved. The preview stays in memory and requires a Mapbox map style.",
            foreground="#555",
            wraplength=700,
        ).pack(anchor="w")

        ttk.Label(outer, text="Map style").pack(anchor="w", pady=(16, 5))
        self.map_style_picker = ttk.Combobox(
            outer,
            textvariable=self.map_style,
            state="readonly",
            values=self.ALL_MAP_STYLES,
            width=28,
        )
        self.map_style_picker.pack(anchor="w")
        self.map_style_picker.bind("<<ComboboxSelected>>", self._update_location_controls)

        self.token_row = ttk.Frame(outer)
        ttk.Label(self.token_row, text="Mapbox access token").pack(side="left")
        ttk.Entry(self.token_row, textvariable=self.access_token, show="•", width=42).pack(side="left", padx=10)
        ttk.Button(self.token_row, text="Save settings", command=self.save_token).pack(side="left")
        self.token_info = ttk.Label(
            outer,
            text="Token is stored in settings.json and embedded in Mapbox maps.",
            foreground="#555",
            wraplength=720,
        )

        self.build_button = ttk.Button(
            outer,
            text="Create map from selected locations",
            command=self.build_map,
            style="Accent.TButton",
        )
        self.build_button.pack(anchor="w", pady=20)
        ttk.Label(outer, textvariable=self.status, wraplength=620).pack(anchor="w", pady=5)
        ttk.Label(
            outer,
            text="Address lookups send the selected address field to the chosen geocoding provider.",
            foreground="#555",
            wraplength=620,
        ).pack(anchor="w", side="bottom")
        self.location_mode_picker.bind("<<ComboboxSelected>>", self._on_location_mode_changed)
        self.filter_date_column.trace_add("write", self._update_nominatim_estimate)
        self.filter_start_date.trace_add("write", self._update_nominatim_estimate)
        self.filter_end_date.trace_add("write", self._update_nominatim_estimate)
        self.geocoder_picker.bind("<<ComboboxSelected>>", self._update_nominatim_estimate, add="+")
        self.address_picker.bind("<<ComboboxSelected>>", self._update_nominatim_estimate)
        self._update_location_controls()

    def _update_scroll_region(self, _event: object | None = None) -> None:
        self.canvas.configure(scrollregion=self.canvas.bbox("all"))

    def _resize_scroll_content(self, event: tk.Event) -> None:
        self.canvas.itemconfigure(self._canvas_window, width=event.width)

    def _on_mousewheel(self, event: tk.Event) -> str:
        if getattr(event, "num", None) == 4:
            units = -1
        elif getattr(event, "num", None) == 5:
            units = 1
        elif abs(event.delta) >= 120:
            units = int(-event.delta / 120)
        else:
            units = -1 if event.delta > 0 else 1
        self.canvas.yview_scroll(units, "units")
        return "break"

    def _update_location_controls(self, _event: object | None = None) -> None:
        self._update_map_style_options()
        mode = self.location_mode.get()
        for widget in (
            self.coordinate_row,
            self.address_row,
            self.geography_row,
            self.geocoder_row,
            self.nominatim_row,
            self.mapbox_info_row,
        ):
            if widget.winfo_manager() == "grid":
                widget.grid_remove()

        if mode == "Use latitude / longitude columns":
            self.coordinate_row.grid(row=0, column=0, sticky="w", pady=(8, 0))
        elif mode == "Geocode an address column":
            self.address_row.grid(row=1, column=0, sticky="w", pady=(8, 0))
            self.geography_row.grid(row=2, column=0, sticky="w", pady=(8, 0))
            self.geocoder_row.grid(row=3, column=0, sticky="w", pady=(10, 0))
            if self.geocoder_method.get() == "Nominatim":
                self.nominatim_row.grid(row=4, column=0, sticky="w", pady=(6, 0))
            else:
                self.mapbox_info_row.grid(row=4, column=0, sticky="w", pady=(6, 0))

        show_token = (
            (mode == "Geocode an address column" and self.geocoder_method.get() == "Mapbox")
            or self.map_style.get() != "OpenStreetMap"
        )
        if show_token:
            self.token_row.pack(fill="x", pady=(12, 0), before=self.build_button)
            self.token_info.pack(anchor="w", pady=(4, 0), before=self.build_button)
        else:
            self.token_row.pack_forget()
            self.token_info.pack_forget()
        self._update_nominatim_estimate()

    def _update_map_style_options(self) -> None:
        mapbox_geocoding = (
            self.location_mode.get() == "Geocode an address column"
            and self.geocoder_method.get() == "Mapbox"
        )
        styles = self.MAPBOX_STYLES if mapbox_geocoding else self.ALL_MAP_STYLES
        self.map_style_picker["values"] = styles
        if self.map_style.get() not in styles:
            self.map_style.set(styles[0])

    def _on_geocoder_changed(self, _event: object | None = None) -> None:
        if self.geocoder_method.get() == "Nominatim":
            self.map_style.set("OpenStreetMap")
        self._update_location_controls()

    def _on_location_mode_changed(self, _event: object | None = None) -> None:
        if self.location_mode.get() == "Geocode an address column" and self.geocoder_method.get() == "Nominatim":
            self.map_style.set("OpenStreetMap")
        self._update_location_controls()

    def choose_file(self) -> None:
        chosen = filedialog.askopenfilename(
            filetypes=[("CSV and TSV files", "*.csv *.tsv *.txt"), ("All files", "*.*")]
        )
        if not chosen:
            return
        try:
            self.data_handler.read_csv(chosen)
        except Exception as exc:
            self._show_error("Could not read file", str(exc))
            return

        self.selected_path = Path(chosen)
        headers = self.data_handler.headers
        # Date bounds apply to one source file only. Do not carry them into a
        # newly loaded export (especially a saved coordinate-only map CSV).
        self.filter_start_date.set("")
        self.filter_end_date.set("")
        self.file_label.configure(text=f"{self.selected_path.name} · {self.data_handler.row_count} rows")
        self.column_picker["values"] = headers
        default_column = next((header for header in headers if "severity" in header.lower()), headers[0])
        self.column.set(default_column)
        date_columns = [
            header
            for header in headers
            if "date" in header.lower()
            and any(DataHandler._parse_source_date(row.get(header, "")) is not None for row in self.data_handler.rows)
        ]
        self.date_column_picker["values"] = date_columns
        preferred_date = next((h for h in date_columns if h.strip().lower() == "date"), "")
        self.filter_date_column.set(preferred_date or (date_columns[0] if date_columns else ""))
        if date_columns:
            self.date_column_picker.configure(state="readonly")
            self.start_date_entry.configure(state="normal")
            self.end_date_entry.configure(state="normal")
            self.date_filter_note.configure(text="Both dates are inclusive. Leave either bound blank to keep that side open.")
        else:
            self.date_column_picker.configure(state="disabled")
            self.start_date_entry.configure(state="disabled")
            self.end_date_entry.configure(state="disabled")
            self.date_filter_note.configure(text="No date column was detected in this file.")
        self.latitude_picker["values"] = headers
        self.longitude_picker["values"] = headers
        self.address_picker["values"] = headers
        lat_col = next((h for h in headers if h.strip().lower() in {"lat", "latitude"} or "latitude" in h.lower()), "")
        lon_col = next((h for h in headers if h.strip().lower() in {"lon", "lng", "longitude"} or "longitude" in h.lower()), "")
        address_col = next((h for h in headers if "address" in h.lower()), "")
        self.latitude_picker.set(lat_col or headers[0])
        self.longitude_picker.set(lon_col or headers[0])
        self.address_picker.set(address_col or headers[0])
        modes = []
        if lat_col and lon_col:
            modes.append("Use latitude / longitude columns")
        if address_col:
            modes.append("Geocode an address column")
        self.location_mode_picker["values"] = modes
        self.location_mode.set(modes[0] if modes else "")
        if self.location_mode.get() == "Geocode an address column" and self.geocoder_method.get() == "Nominatim":
            self.map_style.set("OpenStreetMap")
        self._update_location_controls()
        self._update_nominatim_estimate()
        self.status.set("Ready. Existing coordinates will be used directly, or choose address lookup.")

    def clear_date_filter(self) -> None:
        self.filter_start_date.set("")
        self.filter_end_date.set("")

    def _update_nominatim_estimate(self, *_args: object) -> None:
        if (
            not self.data_handler.row_count
            or self.location_mode.get() != "Geocode an address column"
            or self.geocoder_method.get() != "Nominatim"
        ):
            self.nominatim_estimate.set("")
            return
        try:
            rows = self.data_handler.filter_rows_by_date(
                self.data_handler.rows,
                self.filter_date_column.get(),
                self.filter_start_date.get(),
                self.filter_end_date.get(),
            )
        except ValueError:
            self.nominatim_estimate.set("Enter valid filter dates to calculate the estimate.")
            return
        if not rows:
            self.nominatim_estimate.set(
                f"No rows match this range in '{self.filter_date_column.get()}'. Check the selected date column."
            )
            return
        address_column = self.address_picker.get()
        addresses = {
            str(row.get(address_column, "")).strip().casefold()
            for row in rows
            if str(row.get(address_column, "")).strip()
        }
        if not addresses:
            self.nominatim_estimate.set("Rows match this date range, but their selected address fields are blank.")
            return
        minimum_seconds = max(0, len(addresses) - 1) * 1.1
        if minimum_seconds < 60:
            estimate = f"{minimum_seconds:.1f} seconds"
        else:
            estimate = f"{minimum_seconds / 60:.1f} minutes"
        self.nominatim_estimate.set(
            f"Minimum wait estimate: about {estimate} for {len(addresses)} unique addresses; network time adds to this."
        )

    def build_map(self) -> None:
        if not self.data_handler.row_count:
            messagebox.showinfo("Select a file", "Choose a CSV or TSV file first.")
            return
        mode = self.location_mode.get()
        if mode not in {"Use latitude / longitude columns", "Geocode an address column"}:
            self._show_error("Choose a location source", "Choose coordinate columns or an address column.")
            return
        options = {
            "mode": mode,
            "severity": self.column.get(),
            "date_column": self.filter_date_column.get(),
            "start_date": self.filter_start_date.get().strip(),
            "end_date": self.filter_end_date.get().strip(),
            "latitude": self.latitude_picker.get(),
            "longitude": self.longitude_picker.get(),
            "address": self.address_picker.get(),
            "geocoder_method": self.geocoder_method.get(),
            "nominatim_domain": self.nominatim_domain.get().strip(),
            "state": self.state.get().strip(),
            "country": self.country.get().strip(),
            "country_code": self.COUNTRY_CODES.get(self.country.get(), ""),
            "access_token": self.access_token.get().strip(),
            "map_style": self._selected_map_style(),
        }
        self.status.set("Processing entries: 0 processed, preparing total…")
        threading.Thread(target=self._build_map_worker, args=(options,), daemon=True).start()

    def _build_map_worker(self, options: dict[str, str]) -> None:
        try:
            source_rows = self.data_handler.filter_rows_by_date(
                self.data_handler.rows,
                options["date_column"],
                options["start_date"],
                options["end_date"],
            )
            if not source_rows:
                raise ValueError("No rows match the selected date range.")
            map_title = self._map_title(
                source_rows,
                options["date_column"],
                options["start_date"],
                options["end_date"],
            )

            def report_progress(processed: int, total: int) -> None:
                remaining = max(0, total - processed)
                self.after(
                    0,
                    lambda p=processed, r=remaining, t=total: self.status.set(
                        f"Processing entries: {p} processed, {r} remaining (of {t})."
                    ),
                )

            report_progress(0, len(source_rows))
            if (
                options["mode"] == "Geocode an address column"
                and options["geocoder_method"] == "Mapbox"
                and options["map_style"] == "open-street-map"
            ):
                raise ValueError("Mapbox geocoding results must be shown on a Mapbox map. Choose a Mapbox map style.")
            if options["mode"] == "Use latitude / longitude columns":
                map_data = self.data_handler.get_coordinate_data(
                    options["latitude"],
                    options["longitude"],
                    options["severity"],
                    rows=source_rows,
                    progress_callback=report_progress,
                    date_column=options["date_column"] or None,
                )
            else:
                generator = LocationGenerator(
                    options["geocoder_method"],
                    nominatim_domain=options["nominatim_domain"],
                    mapbox_access_token=options["access_token"],
                    state=options["state"],
                    country=options["country"],
                    country_code=options["country_code"],
                )
                map_data = generator.generate(
                    source_rows,
                    options["address"],
                    options["severity"],
                    progress_callback=report_progress,
                    date_column=options["date_column"] or None,
                )
            if options["mode"] == "Geocode an address column" and options["geocoder_method"] == "Mapbox":
                html = self.heatmap_generator.render_html(
                    map_data,
                    map_style=options["map_style"],
                    access_token=options["access_token"],
                    title=map_title,
                )
                preview_url = self.preview_server.open(html)
                self.after(0, lambda: self._map_ready(len(map_data), preview_url=preview_url))
                return
            timestamped = (
                options["mode"] == "Geocode an address column"
                and options["geocoder_method"] == "Nominatim"
            )
            run_code = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
            data_name = f"map_data_nominatim_{run_code}.csv" if timestamped else "map_data.csv"
            map_name = f"perth_heatmap_nominatim_{run_code}.html" if timestamped else "perth_heatmap.html"
            data_path = self.file_handler.write_csv(map_data, self.file_handler.output_path(data_name))
            map_path = self.heatmap_generator.create(
                map_data,
                self.file_handler.output_path(map_name),
                map_style=options["map_style"],
                access_token=options["access_token"],
                title=map_title,
            )
            self.after(0, lambda: self._map_ready(len(map_data), data_path=data_path, map_path=map_path))
        except Exception as exc:
            self.after(0, lambda error=str(exc): self._map_failed(error))

    def _map_ready(
        self,
        record_count: int,
        data_path: Path | None = None,
        map_path: Path | None = None,
        preview_url: str | None = None,
    ) -> None:
        if preview_url:
            webbrowser.open(preview_url)
            self.status.set(f"Previewing {record_count} temporary Mapbox results in memory; no coordinate files were saved.")
        elif data_path and map_path:
            preview_url = self.preview_server.open_file(map_path)
            webbrowser.open(preview_url)
            self.status.set(
                f"Mapped {record_count} records. Data: {data_path.name}; map: {map_path.name}."
            )

    def _map_failed(self, error: str) -> None:
        self.status.set("Map creation failed.")
        self._show_error("Could not create map", error)

    def _show_error(self, title: str, detail: str) -> None:
        message = detail.strip()
        if len(message) > self.ERROR_DIALOG_MAX_CHARS:
            message = message[: self.ERROR_DIALOG_MAX_CHARS - 24].rstrip() + "…\n\n(Error text shortened.)"
        messagebox.showerror(title, message, parent=self)

    def close(self) -> None:
        self.preview_server.close()
        self.destroy()

    def _country_changed(self, _event: object | None = None) -> None:
        states = self.STATES_BY_COUNTRY.get(self.country.get(), ())
        self.state_picker["values"] = states
        self.state.set(states[0] if states else "")
        self._update_location_controls()

    def _selected_map_style(self) -> str:
        return {
            "OpenStreetMap": "open-street-map",
            "Mapbox Streets": "streets",
            "Mapbox Outdoors": "outdoors",
            "Mapbox Light": "light",
            "Mapbox Dark": "dark",
            "Mapbox Satellite": "satellite",
        }[self.map_style.get()]

    @staticmethod
    def _map_title(
        rows: list[dict[str, str]], date_column: str, start_date: str, end_date: str
    ) -> str:
        title = "Reports by location"
        start_date = start_date.strip()
        end_date = end_date.strip()
        parsed_dates = [
            parsed
            for row in rows
            if (parsed := DataHandler._parse_source_date(row.get(date_column, ""))) is not None
        ] if date_column else []
        first = min(parsed_dates).isoformat() if parsed_dates else "date unavailable"
        last = max(parsed_dates).isoformat() if parsed_dates else "date unavailable"
        title += f" — FROM {start_date or first} TO {end_date or last}"
        return title

    def save_token(self) -> None:
        try:
            path = self.file_handler.save_settings({
                "mapbox_access_token": self.access_token.get().strip(),
                "nominatim_domain": self.nominatim_domain.get().strip(),
            })
        except OSError as exc:
            self._show_error("Could not save settings", str(exc))
            return
        self.status.set(f"Settings saved in {path.name}.")


if __name__ == "__main__":
    FlyMapApp().mainloop()
