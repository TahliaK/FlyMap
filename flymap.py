"""Tkinter desktop interface for the FlyMap heatmap demo."""

from __future__ import annotations

import webbrowser
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from data import DataHandler
from file import FileHandler
from plotter import HeatmapGenerator


class FlyMapApp(tk.Tk):
    """Coordinates file selection, data preparation, plotting, and status UI."""

    def __init__(self) -> None:
        super().__init__()
        self.file_handler = FileHandler()
        self.data_handler = DataHandler(self.file_handler)
        self.heatmap_generator = HeatmapGenerator()
        self.selected_path: Path | None = None

        self.title("FlyMap · Perth heatmap demo")
        self.geometry("700x390")
        self.minsize(620, 350)
        self.column = tk.StringVar()
        self.status = tk.StringVar(value="Choose a CSV or TSV file to begin.")
        self._build_interface()

    def _build_interface(self) -> None:
        outer = ttk.Frame(self, padding=24)
        outer.pack(fill="both", expand=True)
        ttk.Label(outer, text="Perth report heatmap", font=("TkDefaultFont", 19, "bold")).pack(anchor="w")
        ttk.Label(
            outer,
            text="Load a report export, assign synthetic Perth coordinates, and open an interactive Plotly map.",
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
        ttk.Button(
            outer,
            text="Create synthetic dataset and open map",
            command=self.build_map,
            style="Accent.TButton",
        ).pack(anchor="w", pady=20)
        ttk.Label(outer, textvariable=self.status, wraplength=620).pack(anchor="w", pady=5)
        ttk.Label(
            outer,
            text="Coordinates are invented for demonstration and do not represent the submitted addresses.",
            foreground="#555",
            wraplength=620,
        ).pack(anchor="w", side="bottom")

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
        self.status.set("Ready. Only the selected severity value is copied into the demo dataset.")

    def build_map(self) -> None:
        if not self.data_handler.row_count:
            messagebox.showinfo("Select a file", "Choose a CSV or TSV file first.")
            return
        try:
            map_data = self.data_handler.get_map_data(self.column.get())
            data_path = self.data_handler.save_map_data(map_data)
            map_path = self.heatmap_generator.create(map_data, self.file_handler.output_path("perth_heatmap.html"))
            webbrowser.open(map_path.as_uri())
            self.status.set(f"Created {len(map_data)} synthetic points. Data: {data_path.name}; map: {map_path.name}.")
        except Exception as exc:
            messagebox.showerror("Could not create map", str(exc))


if __name__ == "__main__":
    FlyMapApp().mainloop()
