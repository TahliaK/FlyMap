import tkinter as tk
from tkinter import ttk

class FileUploadFrame(tk.Frame):

    def __init__(self, parent, controller):
        super().__init__(parent)
        self._controller = controller
        ttk.Label(self, text="FileUploadFrame", font=("Arial",18)).pack(pady=20)
        ttk.Button(self, text="NextPage", command=lambda: self.nextPage()).pack(pady=5)
    
    def nextPage(self):
        self._controller.openGeoPage()