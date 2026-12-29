"""Tkinter desktop interface for FlyMap, usable version."""

from __future__ import annotations

import webbrowser
import threading
import pycountry
from datetime import datetime
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from ui.fileuploads import FileUploadFrame
from ui.geooptions import GeoOptionsFrame

class FlyMapUi(tk.Tk):

    def __init__(self):
        self.ERROR_DIALOG_MAX_CHARS = 600
        self.COUNTRIES = {c.name: c.alpha_2 for c in pycountry.countries}
        super().__init__()
        self.title("FlyMap")
        self.geometry("820x700")
        self.minsize(720, 600)
        self._pages = {}
        self._build_interface()
        
    
    def _build_interface(self):
        container = tk.Frame(self)
        container.pack(side="top", fill="both", expand=True)
        container.grid_rowconfigure(0, weight=1)
        container.grid_columnconfigure(0, weight=1)


        for PageClass in {FileUploadFrame, GeoOptionsFrame}:
            page_name = PageClass.__name__
            frame = PageClass(parent=container, controller=self)
            self._pages[page_name] = frame
            frame.grid(row=0, column=0, sticky="nsew")

        self.openFileOptions();

    def openFileOptions(self):
        self._pages["FileUploadFrame"].tkraise();

    def openGeoPage(self):
        self._pages["GeoOptionsFrame"].tkraise();

    

if __name__ == '__main__':
    app = FlyMapUi()
    app.mainloop()