import threading
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from datetime import datetime
import pycountry

from location import LocationGenerator
from ui.infotooltip import InfoTooltip

class GeoOptionsFrame(tk.Frame):
    """Location and map options for the selected report."""

    LOCATION_MODES = ("Use latitude / longitude columns", "Geocode an address column")
    COUNTRIES = [country.name for country in pycountry.countries]

    def __init__(self, parent, controller, data_handler=None, location_generator=None):
        super().__init__(parent)
        self._controller = controller
        self.data_handler = data_handler
        self._location_generator = location_generator
        self.generated_locations = []
        self._geocoded_source_rows = []
        self._geocoded_date_column = ""
        self._geocoded_severity_column = ""
        self._completed_lookup_settings = None

        self.location_mode = tk.StringVar(value=self.LOCATION_MODES[0])
        self.state = tk.StringVar(value="Western Australia")
        self.country = tk.StringVar(value="Australia")
        self.geocoder = tk.StringVar(value="Mapbox")
        self.mapbox_access_token = tk.StringVar()
        self.nominatim_domain = tk.StringVar()
        self._address_lookup_complete = False

        outer = ttk.Frame(self, padding=24)
        outer.pack(fill="both", expand=True)
        ttk.Label(outer, text="Choose location options", font=("Arial", 14)).pack(
            pady=20, anchor="w"
        )

        self._build_location_picker(outer)
        self.options_container = ttk.Frame(outer)
        self.options_container.pack(fill="x")
        self._build_coordinate_options(self.options_container)
        self._build_address_options(self.options_container)

        self._update_visible_options()
        navigation = ttk.Frame(outer)
        navigation.pack(fill="x", side="bottom", pady=20)
        ttk.Button(navigation, text="Back", command=self._controller.openFileOptions).pack(side="left")
        self.next_button = ttk.Button(navigation, text="Next", command=self.nextPage, state="disabled")
        self.next_button.pack(side="right")

        for variable in (
            self.location_mode,
            self.latitude_column,
            self.longitude_column,
            self.address_column,
            self.state,
            self.country,
            self.geocoder,
            self.nominatim_domain,
            self.mapbox_access_token,
        ):
            variable.trace_add("write", self._settings_changed)
        self._update_next_state()

    def _build_location_picker(self, parent):
        ttk.Label(parent, text="Location source").pack(anchor="w", pady=(8, 5))
        picker = ttk.Combobox(
            parent,
            textvariable=self.location_mode,
            values=self.LOCATION_MODES,
            state="readonly",
            width=38,
        )
        picker.pack(anchor="w")
        picker.bind("<<ComboboxSelected>>", self._update_visible_options)

    def _build_coordinate_options(self, parent):
        self.coordinate_frame = ttk.LabelFrame(parent, text="Coordinate columns", padding=10)
        self.latitude_column = tk.StringVar()
        self.longitude_column = tk.StringVar()
        row = ttk.Frame(self.coordinate_frame)
        row.pack(fill="x")
        ttk.Label(row, text="Latitude").pack(side="left")
        self.latitude_picker = ttk.Combobox(row, textvariable=self.latitude_column, state="readonly", width=24)
        self.latitude_picker.pack(side="left", padx=(8, 18))
        ttk.Label(row, text="Longitude").pack(side="left")
        self.longitude_picker = ttk.Combobox(row, textvariable=self.longitude_column, state="readonly", width=24)
        self.longitude_picker.pack(side="left", padx=8)

    def _build_address_options(self, parent):
        self.address_frame = ttk.LabelFrame(parent, text="Address lookup", padding=10)
        self.address_column = tk.StringVar()
        row = ttk.Frame(self.address_frame)
        row.pack(fill="x", pady=(0, 8))
        ttk.Label(row, text="Address column").pack(side="left")
        self.address_picker = ttk.Combobox(
            row, textvariable=self.address_column, state="readonly", width=45
        )
        self.address_picker.pack(side="left", padx=8)

        geography = ttk.Frame(self.address_frame)
        geography.pack(fill="x", pady=(0, 8))
        ttk.Label(geography, text="State / region").pack(side="left")
        ttk.Entry(geography, textvariable=self.state, width=25).pack(side="left", padx=(8, 18))
        ttk.Label(geography, text="Country").pack(side="left")
        ttk.Combobox(
            geography,
            textvariable=self.country,
            values=self.COUNTRIES,
            state="readonly",
            width=20,
        ).pack(side="left", padx=8)

        method = ttk.Frame(self.address_frame)
        method.pack(fill="x")
        ttk.Label(method, text="Geocoder").pack(side="left")
        InfoTooltip(method, text="Nominatim is free & allows you to save your data, but slow. Mapbox is faster, but charges money for some uses.").pack(side="left", padx=(4, 0))
        self.geocoder_picker = ttk.Combobox(
            method,
            textvariable=self.geocoder,
            values=("Mapbox", "Nominatim"),
            state="readonly",
            width=16,
        )
        self.geocoder_picker.pack(side="left", padx=8)
        self.geocoder_picker.bind("<<ComboboxSelected>>", self._update_visible_options)

        self.nominatim_row = ttk.Frame(self.address_frame)
        self.nominatim_row.pack(fill="x", pady=(8, 0))
        ttk.Label(self.nominatim_row, text="Nominatim domain").pack(side="left")
        InfoTooltip(self.nominatim_row, text="For OpenStreetMap's public nominatim, use 'nominatim.openstreetmap.org'").pack(
            side="left", padx=(4, 0)
        )
        ttk.Entry(self.nominatim_row, textvariable=self.nominatim_domain, width=40).pack(side="left", padx=8)

        self.mapbox_row = ttk.Frame(self.address_frame)
        self.mapbox_row.pack(fill="x", pady=(8, 0))
        ttk.Label(self.mapbox_row, text="Mapbox access token").pack(side="left")
        InfoTooltip(self.mapbox_row, text="You can find this on mapbox.com once you create an account & log in").pack(
            side="left", padx=(4, 0)
        )
        ttk.Entry(self.mapbox_row, textvariable=self.mapbox_access_token, show="•", width=40).pack(
            side="left", padx=8
        )

        self.address_load_btn = ttk.Button(
            self.address_frame,
            text="Lookup addresses",
            command=self.load_addresses,
        )
        self.address_load_btn.pack(anchor="w", pady=8)

        self.address_loading_frame = ttk.Frame(self.address_frame)
        self.address_loading_bar = ttk.Progressbar(self.address_loading_frame, mode="determinate", maximum=self.data_handler.row_count, length=220)
        self.address_loading_bar.pack(side="left")
        self.address_loading_count = ttk.Label(self.address_loading_frame, text="? of ?")
        self.address_loading_count.pack(side="left")
        self.save_data_button = ttk.Button(
            self.address_frame,
            text="Save geocoded data",
            command=self.save_geocoded_data,
        )


    def load_addresses(self):
        if not self.data_handler or not self.data_handler.row_count:
            messagebox.showerror("No report loaded", "Choose a report file before looking up addresses.")
            return

        settings = self._settings_for_lookup()
        if not settings["addressColumn"]:
            messagebox.showerror("Choose an address column", "Select the column containing the addresses to look up.")
            return

        rows = self.data_handler.rows
        if settings["useDateFilter"]:
            try:
                rows = self.data_handler.filter_rows_by_date(
                    rows,
                    settings["dateColumn"],
                    settings["dateFrom"],
                    settings["dateTo"],
                )
            except ValueError as exc:
                messagebox.showerror("Invalid date filter", str(exc), parent=self)
                return
            if not rows:
                messagebox.showinfo(
                    "No rows in date range",
                    "No report rows match the selected date range.",
                    parent=self,
                )
                return
        self._address_lookup_complete = False
        self.generated_locations = []
        self._geocoded_source_rows = []
        self._geocoded_date_column = ""
        self._update_save_button()
        self._update_next_state()
        self.address_load_btn.configure(state="disabled")
        self.address_loading_bar.configure(maximum=len(rows), value=0)
        self.address_loading_count.configure(text=f"0 of {len(rows)}")
        self.display_address_loading()
        threading.Thread(target=self._generate_addresses, args=(rows, settings), daemon=True).start()

    def _generate_addresses(self, rows, settings):
        try:
            country = pycountry.countries.get(name=settings["country"])
            if country is None:
                raise ValueError(f"Could not determine a country code for {settings['country']}.")

            generator = self._location_generator or LocationGenerator(
                settings["geocoder"],
                nominatim_domain=settings["nominatimDomain"],
                mapbox_access_token=settings["mapboxAccessToken"],
                state=settings["state"],
                country=settings["country"],
                country_code=country.alpha_2,
            )

            def report_progress(processed, total):
                self.after(0, self._show_address_progress, processed, total)

            locations = generator.generate(
                rows,
                settings["addressColumn"],
                severity_column=settings["severityColumn"] or None,
                progress_callback=report_progress,
                date_column=settings["dateColumn"] or None,
            )
            self.after(0, self._addresses_ready, locations, len(rows), rows, settings)
        except Exception as exc:
            self.after(0, self._addresses_failed, str(exc))

    def _show_address_progress(self, processed, total):
        self.address_loading_bar.configure(maximum=total, value=processed)
        self.address_loading_count.configure(text=f"{processed} of {total}")

    def _addresses_ready(self, locations, processed_count, source_rows, settings):
        self.generated_locations = locations
        self._geocoded_source_rows = source_rows
        self._geocoded_date_column = settings["dateColumn"]
        self._geocoded_severity_column = settings["severityColumn"]
        self._completed_lookup_settings = settings.copy()
        self._address_lookup_complete = True
        self._update_save_button()
        self._update_next_state()
        self.address_load_btn.configure(state="normal")
        messagebox.showinfo(
            "Address lookup complete",
            f"Processed {processed_count} rows; geocoded {len(locations)} addresses.",
        )

    def _addresses_failed(self, error):
        self._update_save_button()
        self.address_load_btn.configure(state="normal")
        messagebox.showerror("Address lookup failed", error)

    def save_geocoded_data(self):
        if not self.generated_locations or self.geocoder.get() != "Nominatim":
            return
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
        output_dir = self.data_handler.file_handler.OUTPUT_DIR
        path = filedialog.asksaveasfilename(
            parent=self,
            title="Save geocoded data",
            initialdir=str(output_dir),
            initialfile=f"map_data_nominatim_{timestamp}.csv",
            defaultextension=".csv",
            filetypes=(("CSV files", "*.csv"), ("All files", "*.*")),
        )
        if not path:
            return
        try:
            saved_rows = []
            for location in self.generated_locations:
                source_index = int(location["record_id"].rsplit("-", 1)[1]) - 1
                source_row = self._geocoded_source_rows[source_index]
                source_severity = (source_row.get(self._geocoded_severity_column, "") or "").strip()
                saved_rows.append({
                    "record_id": location["record_id"],
                    "record_datetime": source_row.get(self._geocoded_date_column, "") if self._geocoded_date_column else "",
                    "latitude": location["latitude"],
                    "longitude": location["longitude"],
                    "coordinate_type": location["coordinate_type"],
                    "severity": source_severity or location["severity"],
                })
            saved_path = self.data_handler.file_handler.write_csv(saved_rows, path)
        except Exception as exc:
            messagebox.showerror("Could not save geocoded data", str(exc))
            return
        messagebox.showinfo(
            "Geocoded data saved",
            f"Saved {len(self.generated_locations)} rows to:\n{saved_path}",
        )

    def display_address_loading(self):
        self.address_loading_frame.pack(after=self.address_load_btn, fill="x")

    def update_address_loading(self, totalSoFar):
        self.address_loading_bar["value"] = totalSoFar
        self.address_loading_count.configure(text=f"{totalSoFar} of {self.data_handler.row_count}")

    def refresh_columns(self, reset_results=False):
        if reset_results:
            self._address_lookup_complete = False
            self.generated_locations = []
            self._geocoded_source_rows = []
            self._geocoded_date_column = ""
            self._geocoded_severity_column = ""
            self._completed_lookup_settings = None
            self._update_save_button()
        headers = self.data_handler.headers if self.data_handler else []
        for picker in (self.latitude_picker, self.longitude_picker, self.address_picker):
            picker["values"] = headers
        if reset_results or self.latitude_column.get() not in headers:
            self.latitude_column.set(self._find_header(headers, "lat"))
        if reset_results or self.longitude_column.get() not in headers:
            self.longitude_column.set(self._find_header(headers, "lon", "lng", "long"))
        if reset_results or self.address_column.get() not in headers:
            self.address_column.set(self._find_header(headers, "address", "location"))
        self._update_next_state()

    def getSettings(self):
        return {
            "locationMode": self.location_mode.get(),  # "Use latitude / longitude columns" or "Geocode an address column"
            "latitudeColumn": self.latitude_column.get(),  # source CSV/TSV column name
            "longitudeColumn": self.longitude_column.get(),  # source CSV/TSV column name
            "addressColumn": self.address_column.get(),  # source CSV/TSV column name
            "state": self.state.get(),  # state or region name, e.g. "Western Australia"
            "country": self.country.get(),  # full country name, e.g. "Australia"
            "geocoder": self.geocoder.get(),  # "Mapbox" or "Nominatim"
            "nominatimDomain": self.nominatim_domain.get(),  # hostname or URL for the Nominatim service
            "mapboxAccessToken": self.mapbox_access_token.get(),  # Mapbox public access token
        }

    def _settings_for_lookup(self):
        settings = self.getSettings()
        upload_settings = self._controller._pages["FileUploadFrame"].getSettings()
        settings["severityColumn"] = upload_settings["severityColumn"]
        settings["dateColumn"] = upload_settings["dateColumn"]
        settings["useDateFilter"] = upload_settings["useDateFilter"]
        settings["dateFrom"] = upload_settings["dateFrom"] if upload_settings["useDateFilter"] else ""
        settings["dateTo"] = upload_settings["dateTo"] if upload_settings["useDateFilter"] else ""
        return settings

    @staticmethod
    def _find_header(headers, *terms):
        return next((header for header in headers if any(term in header.lower() for term in terms)), "")

    def _update_visible_options(self, _event=None):
        self.coordinate_frame.pack_forget()
        self.address_frame.pack_forget()
        self.address_loading_frame.pack_forget()
        if self.location_mode.get() == self.LOCATION_MODES[0]:
            self.coordinate_frame.pack(fill="x", pady=(0, 0))
        else:
            self.address_frame.pack(fill="x", pady=(0, 0))
            if self.geocoder.get() == "Nominatim":
                self.nominatim_row.pack(fill="x", pady=(8, 0), before=self.address_load_btn)
                self.mapbox_row.pack_forget()
            else:
                self.nominatim_row.pack_forget()
                self.mapbox_row.pack(fill="x", pady=(8, 0), before=self.address_load_btn)
        self._update_next_state()

    def _settings_changed(self, *_args):
        self._address_lookup_complete = False
        self.generated_locations = []
        self._geocoded_source_rows = []
        self._geocoded_date_column = ""
        self._geocoded_severity_column = ""
        self._completed_lookup_settings = None
        self._update_save_button()
        self._update_next_state()

    def _update_save_button(self):
        if not hasattr(self, "save_data_button"):
            return
        if self._lookup_is_current() and self.geocoder.get() == "Nominatim":
            self.save_data_button.pack(fill="x", pady=(8, 0), after=self.address_loading_frame)
        else:
            self.save_data_button.pack_forget()

    def _update_next_state(self):
        if not hasattr(self, "next_button"):
            return
        if self.location_mode.get() == self.LOCATION_MODES[0]:
            ready = bool(self.latitude_column.get() and self.longitude_column.get()) and (
                self.latitude_column.get() != self.longitude_column.get()
            )
        else:
            ready = self._lookup_is_current()
        self.next_button.configure(state="normal" if ready else "disabled")

    def _lookup_is_current(self):
        if not self._address_lookup_complete or self._completed_lookup_settings is None:
            return False
        try:
            return self._completed_lookup_settings == self._settings_for_lookup()
        except (AttributeError, KeyError):
            return False

    def nextPage(self):
        self._controller.geo_settings = self.getSettings()
        self._controller.openDataPage()
        self._controller.openDataPage()
