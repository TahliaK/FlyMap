import calendar
from datetime import date
import tkinter as tk
from tkinter import ttk, filedialog

from .monthyearpicker import MonthYearPicker

class FileUploadFrame(tk.Frame):

    def __init__(self, parent, controller, data_handler=None):
        super().__init__(parent)

        if(data_handler == None):
            raise Error("Didn't set up FileUploadFame dataHandler")
        self.data_handler = data_handler

        self._controller = controller
        outer = ttk.Frame(self, padding=24)

        ttk.Label(outer, 
            text="Select your list of pest sightings", 
            font=("Arial",14)
            ).pack(pady=20, anchor="w")


        row = ttk.Frame(outer)
        row.pack(fill='x')

        # Upload file
        self._uploadBtn = ttk.Button(row, text="Choose file", command=self.selectFile)
        self._uploadBtn.pack(pady=10, side="left")
        self._uploadStatus = ttk.Label(row, text="No files selected", wraplength=350)
        self._uploadStatus.pack(side="left", padx=20)


        # Select severity
        self.severity_column_name = tk.StringVar()
        ttk.Label(outer, text="Severity column (used to weight the heatmap)").pack(anchor="w", pady=(18, 5))
        self.severity_column_picker = ttk.Combobox(outer, textvariable=self.severity_column_name, state="disabled", width=55)
        self.severity_column_picker.pack(anchor="w")


        #Date
        self.useDateFilter = tk.BooleanVar(value=False)

        self.dateFilterCheckbox = ttk.Checkbutton(outer, text="Filter by date", variable=self.useDateFilter, state="disabled", command=self._onFilterToggle)
        self.dateFilterCheckbox.pack(pady=20, anchor="w")

        inner = ttk.LabelFrame(outer, text="Filter by date", padding=10)

        self.date_column_name = tk.StringVar()
        date_column_row = ttk.Frame(inner)
        date_column_row.pack(fill="x", padx=20, pady=(4, 8))
        ttk.Label(date_column_row, text="Date column").pack(side="left", padx=(0, 8))
        self.date_column_picker = ttk.Combobox(
            date_column_row,
            textvariable=self.date_column_name,
            state="disabled",
            width=40,
        )
        self.date_column_picker.pack(side="left")
        
        from_row = ttk.Frame(inner)
        from_row.pack(fill='x', padx=20)
        ttk.Label(from_row, text="From", font=("Arial", 8)).pack(pady=5, side="left")
        from_selector = MonthYearPicker(from_row, start_year=2020, command=self._on_filter)
        from_selector.pack(side="left")
        self.from_selector = from_selector

        to_row = ttk.Frame(inner)
        to_row.pack(fill='x', padx=20)
        ttk.Label(to_row, text="To", font=("Arial", 8)).pack(pady=5, side="left")
        to_selector = MonthYearPicker(to_row, start_year=2020, command=self._on_filter)
        to_selector.pack(side="left")
        self.to_selector = to_selector

        #inner.pack(fill="x", pady=20)
        self.dateFilterFrame = inner

        # Estimate number of entries
        self.nEntries = ttk.Label(outer, text="", font=("Arial", 10))
        self.nEntries.pack(pady=5, padx=10, anchor="w")

        # End page
        self.nextBtn = ttk.Button(outer, text="Next", state="disabled", command=lambda: self.nextPage())
        self.nextBtn.pack(pady=20, anchor="w")
        outer.pack(side="left", fill="both", expand=True)

    def getSettings(self):
        from_month, from_year = self.from_selector.get()
        to_month, to_year = self.to_selector.get()

        start = date(from_year, from_month, 1).isoformat()
        end = date(
            to_year,
            to_month,
            calendar.monthrange(to_year, to_month)[1],
        ).isoformat()

        return {
            "filepath": self.filepath, #string
            "severityColumn": self.severity_column_name.get(), #source column used for severity values
            "dateColumn": self.date_column_name.get(), #source column used for record_datetime
            "useDateFilter": self.useDateFilter.get(), #true/false
            "dateFrom": start,  #date obj
            "dateTo": end       #date obj
        }

    def nextPage(self):
        self._controller.openGeoPage()

    def selectFile(self):
        filetypes = (
            ("CSV file", "*.csv *.tsv *txt"),
            ("All files", "*.*")
        )

        self.filepath = filedialog.askopenfilename(
            title="Select a file to upload",
            filetypes=filetypes
        )

        if self.filepath:
            self._uploadStatus.config(text=f"{self.filepath}")

            try:
                self.data_handler.read_csv(self.filepath)
            except Exception as exc:
                self._uploadStatus.configure(text=f"Error: {str(exc)}")
                return

            geo_page = self._controller._pages.get("GeoOptionsFrame")
            if geo_page:
                geo_page.refresh_columns(reset_results=True)

            self._fillSeverityHeaders()
            self.dateFilterCheckbox.configure(state="enabled")
            self.nEntries.configure(text=f"Number of entries: {self.data_handler.row_count}")
            self.nextBtn.configure(state="enabled")

    def _onFilterToggle(self):
        if(self.useDateFilter.get()):
            self.dateFilterFrame.pack(fill="x", pady=20, after=self.dateFilterCheckbox)
        else:
            self.dateFilterFrame.pack_forget()

    def _on_filter(self, *_args):
        rows = self.data_handler.rows

        if self.useDateFilter.get():
            from_month, from_year = self.from_selector.get()
            to_month, to_year = self.to_selector.get()

            start = date(from_year, from_month, 1).isoformat()
            end = date(
                to_year,
                to_month,
                calendar.monthrange(to_year, to_month)[1],
            ).isoformat()

            rows = self.data_handler.filter_rows_by_date(
                rows,
                self.date_column_name.get(),
                start,
                end,
            )

        self.nEntries.config(text=f"Number of entries: {len(rows)}")

    def _fillSeverityHeaders(self):
        self.severity_column_picker.configure(state="readonly")
        headers = self.data_handler.headers
        self.severity_column_picker["values"] = self.data_handler.headers
        default_column = next((header for header in headers if "sev" in header.lower()), headers[0])
        self.severity_column_name.set(default_column)
        self.date_column_picker.configure(state="readonly")
        self.date_column_picker["values"] = headers
        default_date_column = next((header for header in headers if "date" in header.lower()), "")
        self.date_column_name.set(default_date_column)
