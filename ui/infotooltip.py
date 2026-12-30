import tkinter as tk
from tkinter import ttk


class InfoTooltip(ttk.Label):
    """A compact hover-tooltip info badge (ⓘ) for ttk layouts."""

    def __init__(
        self,
        parent,
        text: str,
        badge: str = "ⓘ",
        delay_ms: int = 250,
        wraplength: int = 260,
        **kwargs,
    ):
        kwargs.setdefault("cursor", "question_arrow")
        kwargs.setdefault("foreground", "#0066cc")
        super().__init__(parent, text=badge, **kwargs)

        self.text = text
        self.delay_ms = delay_ms
        self.wraplength = wraplength
        self._after_id = None
        self._tip_window = None

        self.bind("<Enter>", self._schedule_show)
        self.bind("<Leave>", self._hide)
        self.bind("<ButtonPress>", self._hide)
        self.bind("<Destroy>", self._hide)

    def _schedule_show(self, _event=None):
        self._cancel_schedule()
        self._after_id = self.after(self.delay_ms, self._show)

    def _cancel_schedule(self):
        if self._after_id is not None:
            self.after_cancel(self._after_id)
            self._after_id = None

    def _show(self):
        if self._tip_window or not self.text:
            return

        tw = tk.Toplevel(self)
        tw.withdraw()  # Build and measure while hidden
        tw.wm_overrideredirect(True)

        label = tk.Label(
            tw,
            text=self.text,
            justify="left",
            background="#ffffe0",
            foreground="#1a1a1a",
            relief="solid",
            borderwidth=1,
            padx=8,
            pady=5,
            wraplength=self.wraplength,
            font=("TkDefaultFont", 9),
        )
        label.pack()

        tw.update_idletasks()  # Force size calculation before showing
        x = self.winfo_rootx() + self.winfo_width() + 6
        y = self.winfo_rooty() - 2
        tw.wm_geometry(f"+{x}+{y}")

        tw.deiconify()
        tw.attributes("-topmost", True)
        self._tip_window = tw

    def _hide(self, _event=None):
        self._cancel_schedule()
        if self._tip_window is not None:
            self._tip_window.destroy()
            self._tip_window = None


# --- Example usage next to a label ---
if __name__ == "__main__":
    root = tk.Tk()
    root.title("InfoTooltip Demo")
    root.geometry("360x140")

    frame = ttk.Frame(root, padding=16)
    frame.pack(fill="both", expand=True)

    label_row = ttk.Frame(frame)
    label_row.grid(row=0, column=0, sticky="w", pady=(0, 4))

    ttk.Label(label_row, text="Billing Period").pack(side="left")
    InfoTooltip(
        label_row,
        text="Select the month and year for the statement you want to export.",
    ).pack(side="left", padx=(4, 0))

    ttk.Combobox(
        frame, values=["Jan 2026", "Feb 2026", "Mar 2026"], state="readonly"
    ).grid(row=1, column=0, sticky="ew")

    root.mainloop()