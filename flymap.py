"""Tkinter desktop interface for the FlyMap heatmap demo."""

from __future__ import annotations

import webbrowser
import threading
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
        outer = ttk.Frame(self, padding=24)
        outer.pack(fill="both", expand=True)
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

        geocoder_row = ttk.Frame(self.location_options)
        self.geocoder_row = geocoder_row
        ttk.Label(geocoder_row, text="Address lookup method").pack(side="left")
        self.geocoder_picker = ttk.Combobox(
            geocoder_row, textvariable=self.geocoder_method, state="readonly",
            values=("Mapbox", "Nominatim"), width=16,
        )
        self.geocoder_picker.pack(side="left", padx=8)
        self.geocoder_picker.bind("<<ComboboxSelected>>", self._update_location_controls)

        self.nominatim_row = ttk.Frame(self.location_options)
        ttk.Label(self.nominatim_row, text="Nominatim domain").pack(side="left")
        ttk.Entry(self.nominatim_row, textvariable=self.nominatim_domain, width=40).pack(side="left", padx=8)
        ttk.Label(
            self.nominatim_row,
            text="Limit: 1 address per second. FlyMap waits 1.1 seconds between requests.",
            foreground="#555",
            wraplength=700,
        ).pack(anchor="w", pady=(4, 0))

        self.mapbox_info_row = ttk.Frame(self.location_options)
        ttk.Label(
            self.mapbox_info_row,
            text="Mapbox results are temporary and previewed from memory; use a Mapbox map style.",
            foreground="#555",
            wraplength=700,
        ).pack(anchor="w")

        ttk.Label(outer, text="Map style").pack(anchor="w", pady=(16, 5))
        self.map_style_picker = ttk.Combobox(
            outer,
            textvariable=self.map_style,
            state="readonly",
            values=("OpenStreetMap", "Mapbox Streets", "Mapbox Outdoors", "Mapbox Light", "Mapbox Dark", "Mapbox Satellite"),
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
        self.location_mode_picker.bind("<<ComboboxSelected>>", self._update_location_controls)
        self._update_location_controls()

    def _update_location_controls(self, _event: object | None = None) -> None:
        mode = self.location_mode.get()
        for widget in (
            self.coordinate_row,
            self.address_row,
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
            self.geocoder_row.grid(row=2, column=0, sticky="w", pady=(10, 0))
            if self.geocoder_method.get() == "Nominatim":
                self.nominatim_row.grid(row=3, column=0, sticky="w", pady=(6, 0))
            else:
                self.mapbox_info_row.grid(row=3, column=0, sticky="w", pady=(6, 0))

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

    def choose_file(self) -> None:
        chosen = filedialog.askopenfilename(
            filetypes=[("CSV and TSV files", "*.csv *.tsv *.txt"), ("All files", "*.*")]
        )
        if not chosen:
            return
        try:
            self.data_handler.read_csv(chosen)
        except Exception as exc:
            messagebox.showerror("Could not read file", str(exc))
            return

        self.selected_path = Path(chosen)
        headers = self.data_handler.headers
        self.file_label.configure(text=f"{self.selected_path.name} · {self.data_handler.row_count} rows")
        self.column_picker["values"] = headers
        default_column = next((header for header in headers if "severity" in header.lower()), headers[0])
        self.column.set(default_column)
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
        self._update_location_controls()
        self.status.set("Ready. Existing coordinates will be used directly, or choose address lookup.")

    def build_map(self) -> None:
        if not self.data_handler.row_count:
            messagebox.showinfo("Select a file", "Choose a CSV or TSV file first.")
            return
        mode = self.location_mode.get()
        if mode not in {"Use latitude / longitude columns", "Geocode an address column"}:
            messagebox.showerror("Choose a location source", "Choose coordinate columns or an address column.")
            return
        options = {
            "mode": mode,
            "severity": self.column.get(),
            "latitude": self.latitude_picker.get(),
            "longitude": self.longitude_picker.get(),
            "address": self.address_picker.get(),
            "geocoder_method": self.geocoder_method.get(),
            "nominatim_domain": self.nominatim_domain.get().strip(),
            "access_token": self.access_token.get().strip(),
            "map_style": self._selected_map_style(),
        }
        self.status.set("Preparing map data…")
        threading.Thread(target=self._build_map_worker, args=(options,), daemon=True).start()

    def _build_map_worker(self, options: dict[str, str]) -> None:
        try:
            if (
                options["mode"] == "Geocode an address column"
                and options["geocoder_method"] == "Mapbox"
                and options["map_style"] == "open-street-map"
            ):
                raise ValueError("Mapbox geocoding results must be shown on a Mapbox map. Choose a Mapbox map style.")
            if options["mode"] == "Use latitude / longitude columns":
                map_data = self.data_handler.get_coordinate_data(
                    options["latitude"], options["longitude"], options["severity"]
                )
            else:
                generator = LocationGenerator(
                    options["geocoder_method"],
                    nominatim_domain=options["nominatim_domain"],
                    mapbox_access_token=options["access_token"],
                )
                map_data = generator.generate(
                    self.data_handler.rows,
                    options["address"],
                    options["severity"],
                )
            if options["mode"] == "Geocode an address column" and options["geocoder_method"] == "Mapbox":
                html = self.heatmap_generator.render_html(
                    map_data,
                    map_style=options["map_style"],
                    access_token=options["access_token"],
                )
                preview_url = self.preview_server.open(html)
                self.after(0, lambda: self._map_ready(len(map_data), preview_url=preview_url))
                return
            data_path = self.file_handler.write_csv(map_data, self.file_handler.output_path("map_data.csv"))
            map_path = self.heatmap_generator.create(
                map_data,
                self.file_handler.output_path("perth_heatmap.html"),
                map_style=options["map_style"],
                access_token=options["access_token"],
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
            webbrowser.open(map_path.as_uri())
            self.status.set(f"Mapped {record_count} records. Data: {data_path.name}; map: {map_path.name}.")

    def _map_failed(self, error: str) -> None:
        self.status.set("Map creation failed.")
        messagebox.showerror("Could not create map", error)

    def close(self) -> None:
        self.preview_server.close()
        self.destroy()

    def _selected_map_style(self) -> str:
        return {
            "OpenStreetMap": "open-street-map",
            "Mapbox Streets": "streets",
            "Mapbox Outdoors": "outdoors",
            "Mapbox Light": "light",
            "Mapbox Dark": "dark",
            "Mapbox Satellite": "satellite",
        }[self.map_style.get()]

    def save_token(self) -> None:
        try:
            path = self.file_handler.save_settings({
                "mapbox_access_token": self.access_token.get().strip(),
                "nominatim_domain": self.nominatim_domain.get().strip(),
            })
        except OSError as exc:
            messagebox.showerror("Could not save token", str(exc))
            return
        self.status.set(f"Settings saved in {path.name}.")


if __name__ == "__main__":
    FlyMapApp().mainloop()
