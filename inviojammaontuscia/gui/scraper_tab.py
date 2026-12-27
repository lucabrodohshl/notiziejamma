"""
Tab per uno scraper specifico.
"""

import sys
import tkinter as tk
from tkinter import ttk
from typing import Callable

try:
    from PIL import Image, ImageTk
    PIL_AVAILABLE = True
except ImportError:
    PIL_AVAILABLE = False

from .styles import ModernStyle, setup_mousewheel_scrolling
from .components import ModernButton
from .website_list import WebsiteListFrame


class ScraperTab(tk.Frame):
    """Tab per uno scraper specifico."""
    
    def __init__(self, parent, name: str, websites_file: str, logo_path: str, on_run: Callable, on_stop: Callable = None):
        super().__init__(parent, bg=ModernStyle.BG_MEDIUM)
        self.name = name
        self.on_run = on_run
        self.on_stop = on_stop
        self.is_running = False
        self.logo_img = None
        
        self._create_widgets(websites_file, logo_path)
        
    def _create_widgets(self, websites_file: str, logo_path: str):
        # Canvas scrollabile per tutto il contenuto
        canvas = tk.Canvas(self, bg=ModernStyle.BG_MEDIUM, highlightthickness=0)
        scrollbar = ttk.Scrollbar(self, orient="vertical", command=canvas.yview)
        self.scrollable_frame = tk.Frame(canvas, bg=ModernStyle.BG_MEDIUM)
        
        self.scrollable_frame.bind(
            "<Configure>",
            lambda e: canvas.configure(scrollregion=canvas.bbox("all"))
        )
        
        canvas_window = canvas.create_window((0, 0), window=self.scrollable_frame, anchor="nw")
        
        def on_canvas_configure(event):
            canvas.itemconfig(canvas_window, width=event.width)
        canvas.bind("<Configure>", on_canvas_configure)
        
        canvas.configure(yscrollcommand=scrollbar.set)
        
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        
        # Bind mousewheel
        setup_mousewheel_scrolling(canvas, self.scrollable_frame)
        
        # Header con logo (dentro scrollable_frame)
        header = tk.Frame(self.scrollable_frame, bg=ModernStyle.BG_MEDIUM)
        header.pack(fill=tk.X, pady=(0, 20))
        
        # Carica logo
        if PIL_AVAILABLE:
            try:
                img = Image.open(logo_path)
                img = img.resize((60, 60), Image.Resampling.LANCZOS)
                self.logo_img = ImageTk.PhotoImage(img)
                logo_label = tk.Label(header, image=self.logo_img, bg=ModernStyle.BG_MEDIUM)
                logo_label.pack(side=tk.LEFT, padx=(0, 15))
            except Exception as e:
                print(f"Errore caricamento logo: {e}")
        
        title_frame = tk.Frame(header, bg=ModernStyle.BG_MEDIUM)
        title_frame.pack(side=tk.LEFT, fill=tk.Y)
        
        tk.Label(title_frame, text=self.name, font=ModernStyle.get_font(20, "bold"),
                bg=ModernStyle.BG_MEDIUM, fg=ModernStyle.TEXT_PRIMARY).pack(anchor="w")
        
        self.status_label = tk.Label(title_frame, text="Pronto", font=ModernStyle.get_font(11),
                                    bg=ModernStyle.BG_MEDIUM, fg=ModernStyle.SUCCESS)
        self.status_label.pack(anchor="w")
        
        # Lista siti web
        self.website_frame = WebsiteListFrame(self.scrollable_frame, self.name, websites_file)
        self.website_frame.pack(fill=tk.BOTH, expand=True, pady=(0, 20))
        
        # Controlli
        control_frame = tk.Frame(self.scrollable_frame, bg=ModernStyle.BG_MEDIUM)
        control_frame.pack(fill=tk.X, pady=(0, 20))
        
        # Modalità
        mode_frame = tk.Frame(control_frame, bg=ModernStyle.BG_MEDIUM)
        mode_frame.pack(fill=tk.X, pady=(0, 15))
        
        tk.Label(mode_frame, text="Modalità:", font=ModernStyle.get_font(11),
                bg=ModernStyle.BG_MEDIUM, fg=ModernStyle.TEXT_PRIMARY).pack(side=tk.LEFT)
        
        self.mode_var = tk.StringVar(value="once")
        
        modes = [("Una Volta", "once"), ("Loop Continuo", "loop"), ("Storico (no email)", "storico")]
        for text, value in modes:
            rb = tk.Radiobutton(mode_frame, text=text, variable=self.mode_var, value=value,
                               font=ModernStyle.get_font(10), bg=ModernStyle.BG_MEDIUM,
                               fg=ModernStyle.TEXT_PRIMARY, selectcolor=ModernStyle.BG_DARK,
                               activebackground=ModernStyle.BG_MEDIUM,
                               activeforeground=ModernStyle.TEXT_PRIMARY)
            rb.pack(side=tk.LEFT, padx=15)
        
        # Pulsanti avvio e stop
        btn_container = tk.Frame(control_frame, bg=ModernStyle.BG_MEDIUM)
        btn_container.pack(pady=10)
        
        self.run_btn = ModernButton(btn_container, "Avvia Scraper", self._run_clicked, 
                                   width=180, height=45)
        self.run_btn.pack(side=tk.LEFT, padx=5)
        
        self.stop_btn = ModernButton(btn_container, "Ferma", self._stop_clicked, 
                                    width=100, height=45, bg=ModernStyle.ERROR)
        self.stop_btn.pack(side=tk.LEFT, padx=5)
        self.stop_btn.set_state("disabled")
        
    def _run_clicked(self):
        if not self.is_running:
            self.on_run(self.mode_var.get())
            
    def _stop_clicked(self):
        if self.is_running and self.on_stop:
            self.on_stop()
            
    def set_running(self, running: bool):
        self.is_running = running
        if running:
            self.run_btn.set_state("disabled")
            self.stop_btn.set_state("normal")
            self.status_label.config(text="In esecuzione...", fg=ModernStyle.WARNING)
        else:
            self.run_btn.set_state("normal")
            self.stop_btn.set_state("disabled")
            self.status_label.config(text="Pronto", fg=ModernStyle.SUCCESS)
