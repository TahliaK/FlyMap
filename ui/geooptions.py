import tkinter as tk
from tkinter import ttk
import pycountry

class GeoOptionsFrame(tk.Frame):
    """Location and map options for the selected report."""

    LOCATION_MODES = ("Use latitude / longitude columns", "Geocode an address column")
    COUNTRIES = [country.name for country in pycountry.countries]

    def __init__(self, parent, controller, data_handler=None):
        super().__init__(parent)
        self._controller = controller
        self.data_handler = data_handler

        self.location_mode = tk.StringVar(value=self.LOCATION_MODES[0])
        self.state = tk.StringVar(value="Western Australia")
        self.country = tk.StringVar(value="Australia")
        self.geocoder = tk.StringVar(value="Mapbox")

        outer = ttk.Frame(self, padding=24)
        outer.pack(fill="both", expand=True)
        ttk.Label(outer, text="Choose location options", font=("Arial", 14)).pack(
            pady=20, anchor="w"
        )

        self._build_location_picker(outer)
        self._build_coordinate_options(outer)
        self._build_address_options(outer)

        ttk.Button(outer, text="Back", command=self._controller.openFileOptions).pack(
            pady=20, anchor="w"
        )
        self._update_visible_options()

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
        self.nominatim_domain = ttk.Entry(self.nominatim_row, width=40)
        self.nominatim_domain.pack(side="left", padx=8)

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


    def load_addresses(self):
        self.address_loading_bar.configure(maximum=self.data_handler.row_count)
        self.display_address_loading()
        self.update_address_loading(5)

    def display_address_loading(self):
        self.address_loading_frame.pack(after=self.address_load_btn, fill="x")

    def update_address_loading(self, totalSoFar):
        self.address_loading_bar["value"] = totalSoFar
        self.address_loading_count.configure(text=f"{totalSoFar} of {self.data_handler.row_count}")

    def refresh_columns(self):
        headers = self.data_handler.headers if self.data_handler else []
        for picker in (self.latitude_picker, self.longitude_picker, self.address_picker):
            picker["values"] = headers
        self.latitude_column.set(self._find_header(headers, "lat"))
        self.longitude_column.set(self._find_header(headers, "lon", "lng", "long"))
        self.address_column.set(self._find_header(headers, "address", "location"))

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
        }

    @staticmethod
    def _find_header(headers, *terms):
        return next((header for header in headers if any(term in header.lower() for term in terms)), "")

    def _update_visible_options(self, _event=None):
        self.coordinate_frame.pack_forget()
        self.address_frame.pack_forget()
        self.address_loading_frame.pack_forget()
        if self.location_mode.get() == self.LOCATION_MODES[0]:
            self.coordinate_frame.pack(fill="x", pady=(12, 0))
        else:
            self.address_frame.pack(fill="x", pady=(12, 0))
            if self.geocoder.get() == "Nominatim":
                self.nominatim_row.pack(fill="x", pady=(8, 0), before=self.address_load_btn)
            else:
                self.nominatim_row.pack_forget()
