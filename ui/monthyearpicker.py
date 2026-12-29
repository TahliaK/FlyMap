import calendar
from datetime import date
import tkinter as tk
from tkinter import ttk


class MonthYearPicker(ttk.Frame):

    def __init__(self, parent, start_year=2000, end_year=2035, command=None):
        super().__init__(parent)
        self.command = command
        today = date.today()

        # Month names: ['January', 'February', ...]
        self.months = list(calendar.month_name)[1:]
        self.years = [str(y) for y in range(start_year, end_year + 1)]

        # Month Dropdown
        self.month_cb = ttk.Combobox(
            self, values=self.months, state="readonly", width=10
        )
        self.month_cb.current(today.month - 1)
        self.month_cb.pack(side="left", padx=(0, 4))

        # Year Dropdown
        self.year_cb = ttk.Combobox(
            self, values=self.years, state="readonly", width=6
        )
        self.year_cb.set(str(today.year))
        self.year_cb.pack(side="left")

        # Trigger callback when either changes
        self.month_cb.bind("<<ComboboxSelected>>", self._on_change)
        self.year_cb.bind("<<ComboboxSelected>>", self._on_change)

    def _on_change(self, event=None):
        if self.command:
            self.command(self.get())

    def get(self):
        """Returns a (month_int, year_int) tuple, e.g., (12, 2026)."""
        month_num = self.month_cb.current() + 1
        year_num = int(self.year_cb.get())
        return month_num, year_num

    def set(self, month, year):
        """Programmatically set month (1-12) and year."""
        self.month_cb.current(month - 1)
        self.year_cb.set(str(year))


# --- Example Usage ---
if __name__ == "__main__":
    root = tk.Tk()
    root.title("Month/Year Selector")
    root.geometry("260x110")

    status = ttk.Label(root, text="")

    def on_select(selection):
        month, year = selection
        status.config(text=f"Selected: {month:02d}/{year}")

    picker = MonthYearPicker(
        root, start_year=2020, end_year=2030, command=on_select
    )
    picker.pack(pady=15)

    # Initialize label with default selection
    on_select(picker.get())
    status.pack()

    root.mainloop()
