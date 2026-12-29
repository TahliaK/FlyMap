import tkinter as tk
from tkinter import ttk

class GeoOptionsFrame(tk.Frame):

    def __init__(self, parent, controller, data_handler=None):
        super().__init__(parent)
        self._controller = controller
        ttk.Label(self, text="GeoOptionsFrame", font=("Arial",18)).pack(pady=20)
        ttk.Button(self, text="NextPage", command=lambda: self.nextPage()).pack(pady=5)
    
    def nextPage(self):
        self._controller.openFileOptions()