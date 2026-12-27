"""
Finestra principale dell'applicazione News Scraper GUI.
"""

import os
import sys
import threading
import tkinter as tk
from tkinter import ttk, messagebox
from pathlib import Path
from datetime import datetime
import logging
import queue

try:
    from PIL import Image, ImageTk
    PIL_AVAILABLE = True
except ImportError:
    PIL_AVAILABLE = False
    print("Pillow non installato. I loghi non saranno visualizzati.")

from .styles import ModernStyle
from .components import ModernButton, ModernInputDialog, LogHandler
from .scraper_tab import ScraperTab
from .settings_frame import SettingsFrame
from ..config import (
    JAMMA_CONFIG, ONTUSCIA_CONFIG, GIUSTIZIA_CONFIG,
    SCHEDULER_INTERVAL_MINUTES, MAX_DURATION,
    DATA_DIR, get_config_manager, ConfigManager
)

# Paths
LOGOS_DIR = DATA_DIR / "logos"


class NewsScraperGUI:
    """Applicazione GUI principale per il news scraper."""
    
    def __init__(self):
        self.root = tk.Tk()
        self.root.title("News Scraper - Jamma & Ontuscia")
        self.root.geometry("1200x850")
        self.root.minsize(1100, 750)
        self.root.configure(bg=ModernStyle.BG_DARK)
        
        # Immagini per i loghi (devono essere mantenute come attributi)
        self.logo_images = {}
        
        # Flag per fermare gli scraper
        self.stop_flags = {'jamma': False, 'ontuscia': False, 'giustizia': False, 'multi': False}
        
        # Coda log per thread-safe logging
        self.log_queue = queue.Queue()
        
        # Configura logging
        self._setup_logging()
        
        # Crea UI
        self._create_widgets()
        
        # Avvia polling log
        self._poll_logs()
        
        # Gestisci chiusura finestra
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)
        
    def _setup_logging(self):
        handler = LogHandler(self.log_queue)
        handler.setFormatter(logging.Formatter('%(asctime)s - %(levelname)s - %(message)s', datefmt='%H:%M:%S'))
        logger = logging.getLogger()
        logger.addHandler(handler)
        logger.setLevel(logging.INFO)
        
    def _create_widgets(self):
        # Container principale
        main_container = tk.Frame(self.root, bg=ModernStyle.BG_DARK)
        main_container.pack(fill=tk.BOTH, expand=True, padx=20, pady=20)
        
        # Header
        header = tk.Frame(main_container, bg=ModernStyle.BG_DARK)
        header.pack(fill=tk.X, pady=(0, 20))
        
        tk.Label(header, text="News Scraper", font=ModernStyle.get_font(24, "bold"),
                bg=ModernStyle.BG_DARK, fg=ModernStyle.TEXT_PRIMARY).pack(side=tk.LEFT)
        
        tk.Label(header, text="Jamma, Ontuscia & Giustizia", font=ModernStyle.get_font(14),
                bg=ModernStyle.BG_DARK, fg=ModernStyle.TEXT_SECONDARY).pack(side=tk.LEFT, padx=(10, 0), pady=(8, 0))
        
        # Pulsanti globali A+ e A- per la dimensione del font
        font_control_frame = tk.Frame(header, bg=ModernStyle.BG_DARK)
        font_control_frame.pack(side=tk.RIGHT)
        
        tk.Label(font_control_frame, text="Dimensione Font:", font=ModernStyle.get_font(12),
                bg=ModernStyle.BG_DARK, fg=ModernStyle.TEXT_SECONDARY).pack(side=tk.LEFT, padx=(0, 10))
        
        def decrease_global_font():
            ModernStyle.current_font_size = max(10, ModernStyle.current_font_size - 2)
            self._refresh_fonts()
            
        def increase_global_font():
            ModernStyle.current_font_size = min(24, ModernStyle.current_font_size + 2)
            self._refresh_fonts()
        
        minus_btn = tk.Button(font_control_frame, text="A-", font=ModernStyle.get_font(14, "bold"),
                             bg=ModernStyle.BG_DARK, fg=ModernStyle.BG_LIGHT,
                             relief=tk.FLAT, padx=12, pady=4, cursor="hand2",
                             activebackground=None,
                             command=decrease_global_font)
        minus_btn.pack(side=tk.LEFT, padx=3)
        
        plus_btn = tk.Button(font_control_frame, text="A+", font=ModernStyle.get_font(14, "bold"),
                            bg=ModernStyle.BG_DARK, fg=ModernStyle.BG_LIGHT,
                            relief=tk.FLAT, padx=12, pady=4, cursor="hand2",
                            activebackground=None,
                            command=increase_global_font)
        plus_btn.pack(side=tk.LEFT, padx=3)
        
        # Log output in basso (pack prima del notebook con side=BOTTOM per garantire visibilità)
        log_container = tk.Frame(main_container, bg=ModernStyle.BG_DARK)
        log_container.pack(fill=tk.X, side=tk.BOTTOM, pady=(10, 0))
        
        log_header = tk.Frame(log_container, bg=ModernStyle.BG_DARK)
        log_header.pack(fill=tk.X)
        
        tk.Label(log_header, text="Log", font=ModernStyle.get_font(12, "bold"),
                bg=ModernStyle.BG_DARK, fg=ModernStyle.TEXT_PRIMARY).pack(side=tk.LEFT)
        
        ModernButton(log_header, "Pulisci", self._clear_log, width=80, height=28,
                    bg=ModernStyle.BG_LIGHT).pack(side=tk.RIGHT)
        
        self.log_text = tk.Text(log_container, height=5, font=ModernStyle.get_font(9),
                               bg=ModernStyle.BG_DARK, fg=ModernStyle.TEXT_SECONDARY,
                               relief=tk.FLAT, highlightthickness=1,
                               highlightcolor=ModernStyle.BORDER,
                               highlightbackground=ModernStyle.BORDER,
                               state=tk.DISABLED, wrap=tk.WORD)
        self.log_text.pack(fill=tk.X, pady=(5, 0))
        
        # Notebook (tabs) personalizzato
        style = ttk.Style()
        style.theme_use('default')
        style.configure('Custom.TNotebook', background=ModernStyle.BG_DARK, borderwidth=0)
        style.configure('Custom.TNotebook.Tab', background=ModernStyle.BG_MEDIUM, 
                       foreground=ModernStyle.TEXT_PRIMARY, padding=[20, 10],
                       font=ModernStyle.get_font(11))
        style.map('Custom.TNotebook.Tab', 
                 background=[('selected', ModernStyle.BG_LIGHT)],
                 foreground=[('selected', ModernStyle.TEXT_PRIMARY)])
        
        self.notebook = ttk.Notebook(main_container, style='Custom.TNotebook')
        self.notebook.pack(fill=tk.BOTH, expand=True)
        
        # Tab Jamma
        jamma_frame = tk.Frame(self.notebook, bg=ModernStyle.BG_MEDIUM)
        self.notebook.add(jamma_frame, text="  Jamma  ")
        self.jamma_tab = ScraperTab(jamma_frame, "Jamma", 
                                   get_config_manager().get_jamma_config().websites_file,
                                   str(LOGOS_DIR / "jamma.jpg"),
                                   lambda mode: self._run_scraper("jamma", mode),
                                   lambda: self._stop_scraper("jamma"))
        self.jamma_tab.pack(fill=tk.BOTH, expand=True, padx=20, pady=20)

        
        # Tab Ontuscia
        ontuscia_frame = tk.Frame(self.notebook, bg=ModernStyle.BG_MEDIUM)
        self.notebook.add(ontuscia_frame, text="  Ontuscia  ")
        self.ontuscia_tab = ScraperTab(ontuscia_frame, "Ontuscia",
                                      get_config_manager().get_ontuscia_config().websites_file,
                                      str(LOGOS_DIR / "ontuscia.jpg"),
                                      lambda mode: self._run_scraper("ontuscia", mode),
                                      lambda: self._stop_scraper("ontuscia"))
        self.ontuscia_tab.pack(fill=tk.BOTH, expand=True, padx=20, pady=20)
        
        # Tab Giustizia
        giustizia_frame = tk.Frame(self.notebook, bg=ModernStyle.BG_MEDIUM)
        self.notebook.add(giustizia_frame, text="  Giustizia  ")
        self._create_giustizia_tab(giustizia_frame)
        
        # Tab Esegui più di uno
        multi_frame = tk.Frame(self.notebook, bg=ModernStyle.BG_MEDIUM)
        self.notebook.add(multi_frame, text="  Esegui più di uno  ")
        self._create_multi_tab(multi_frame)
        
        # Tab Impostazioni
        settings_frame = tk.Frame(self.notebook, bg=ModernStyle.BG_MEDIUM)
        self.notebook.add(settings_frame, text="  Impostazioni  ")
        self.settings = SettingsFrame(settings_frame, self._on_settings_saved)
        self.settings.pack(fill=tk.BOTH, expand=True, padx=20, pady=20)
        
    def _create_giustizia_tab(self, parent):
        """Crea il tab 'Giustizia Amministrativa'."""
        from .styles import setup_mousewheel_scrolling
        
        # Canvas scrollabile per tutto il contenuto
        canvas = tk.Canvas(parent, bg=ModernStyle.BG_MEDIUM, highlightthickness=0)
        scrollbar = ttk.Scrollbar(parent, orient="vertical", command=canvas.yview)
        scrollable_frame = tk.Frame(canvas, bg=ModernStyle.BG_MEDIUM)
        
        scrollable_frame.bind(
            "<Configure>",
            lambda e: canvas.configure(scrollregion=canvas.bbox("all"))
        )
        
        canvas_window = canvas.create_window((0, 0), window=scrollable_frame, anchor="nw")
        
        def on_canvas_configure(event):
            canvas.itemconfig(canvas_window, width=event.width)
        canvas.bind("<Configure>", on_canvas_configure)
        
        canvas.configure(yscrollcommand=scrollbar.set)
        
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        
        # Bind mousewheel
        setup_mousewheel_scrolling(canvas, scrollable_frame)
        
        # Container dentro il frame scrollabile
        container = tk.Frame(scrollable_frame, bg=ModernStyle.BG_MEDIUM)
        container.pack(fill=tk.BOTH, expand=True, padx=20, pady=20)
        
        # Header
        header = tk.Frame(container, bg=ModernStyle.BG_MEDIUM)
        header.pack(fill=tk.X, pady=(0, 15))
        
        # Logo placeholder (can add giustizia logo later)
        title_frame = tk.Frame(header, bg=ModernStyle.BG_MEDIUM)
        title_frame.pack(side=tk.LEFT, fill=tk.Y)
        
        tk.Label(title_frame, text="Giustizia Amministrativa", font=ModernStyle.get_font(20, "bold"),
                bg=ModernStyle.BG_MEDIUM, fg=ModernStyle.TEXT_PRIMARY).pack(anchor="w")
        
        self.giustizia_status_label = tk.Label(title_frame, text="Pronto", font=ModernStyle.get_font(11),
                                              bg=ModernStyle.BG_MEDIUM, fg=ModernStyle.SUCCESS)
        self.giustizia_status_label.pack(anchor="w")
        
        # Info
        tk.Label(container, text="Cerca sentenze e decisioni nella Giustizia Amministrativa",
                font=ModernStyle.get_font(11), bg=ModernStyle.BG_MEDIUM, 
                fg=ModernStyle.TEXT_SECONDARY).pack(pady=(0, 10))
        
        # Termini di ricerca - Sezione gestibile
        terms_section = tk.Frame(container, bg=ModernStyle.BG_MEDIUM)
        terms_section.pack(fill=tk.BOTH, expand=True, pady=10)
        
        terms_header = tk.Frame(terms_section, bg=ModernStyle.BG_MEDIUM)
        terms_header.pack(fill=tk.X)
        
        tk.Label(terms_header, text="Termini di ricerca:", font=ModernStyle.get_font(11),
                bg=ModernStyle.BG_MEDIUM, fg=ModernStyle.TEXT_PRIMARY).pack(side=tk.LEFT)
        
        self.giustizia_terms_count = tk.Label(terms_header, text="", font=ModernStyle.get_font(10),
                                             bg=ModernStyle.BG_MEDIUM, fg=ModernStyle.TEXT_SECONDARY)
        self.giustizia_terms_count.pack(side=tk.RIGHT)
        
        # Listbox per i termini
        list_frame = tk.Frame(terms_section, bg=ModernStyle.BG_DARK)
        list_frame.pack(fill=tk.BOTH, expand=True, pady=(5, 0))
        
        scrollbar = ttk.Scrollbar(list_frame)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        
        self.giustizia_terms_listbox = tk.Listbox(
            list_frame,
            yscrollcommand=scrollbar.set,
            selectmode=tk.SINGLE,
            width=50,
            height=6,
            font=ModernStyle.get_font(10),
            bg=ModernStyle.BG_DARK,
            fg=ModernStyle.TEXT_PRIMARY,
            selectbackground=ModernStyle.ACCENT,
            selectforeground=ModernStyle.TEXT_PRIMARY,
            highlightthickness=0,
            borderwidth=0,
            relief=tk.FLAT
        )
        self.giustizia_terms_listbox.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=1, pady=1)
        scrollbar.config(command=self.giustizia_terms_listbox.yview)
        
        # Carica i termini
        self._load_giustizia_terms()
        
        # Pulsanti per gestire i termini
        terms_btn_frame = tk.Frame(terms_section, bg=ModernStyle.BG_MEDIUM)
        terms_btn_frame.pack(fill=tk.X, pady=(8, 0))
        
        ModernButton(terms_btn_frame, "Aggiungi", self._add_giustizia_term, width=100, height=32,
                    bg=ModernStyle.SUCCESS).pack(side=tk.LEFT, padx=(0, 5))
        ModernButton(terms_btn_frame, "Modifica", self._edit_giustizia_term, width=100, height=32,
                    bg=ModernStyle.WARNING).pack(side=tk.LEFT, padx=(0, 5))
        ModernButton(terms_btn_frame, "Rimuovi", self._remove_giustizia_term, width=100, height=32,
                    bg=ModernStyle.ERROR).pack(side=tk.LEFT)
        
        # Modalità
        mode_frame = tk.Frame(container, bg=ModernStyle.BG_MEDIUM)
        mode_frame.pack(fill=tk.X, pady=15)
        
        tk.Label(mode_frame, text="Modalità:", font=ModernStyle.get_font(11),
                bg=ModernStyle.BG_MEDIUM, fg=ModernStyle.TEXT_PRIMARY).pack(side=tk.LEFT)
        
        self.giustizia_mode_var = tk.StringVar(value="once")
        modes = [("Una Volta", "once"), ("Loop Continuo", "loop"), ("Storico (no email)", "storico")]
        for text, value in modes:
            rb = tk.Radiobutton(mode_frame, text=text, variable=self.giustizia_mode_var, value=value,
                               font=ModernStyle.get_font(10), bg=ModernStyle.BG_MEDIUM,
                               fg=ModernStyle.TEXT_PRIMARY, selectcolor=ModernStyle.BG_DARK,
                               activebackground=ModernStyle.BG_MEDIUM,
                               activeforeground=ModernStyle.TEXT_PRIMARY)
            rb.pack(side=tk.LEFT, padx=15)
        
        # Pulsanti
        btn_container = tk.Frame(container, bg=ModernStyle.BG_MEDIUM)
        btn_container.pack(pady=15)
        
        self.giustizia_run_btn = ModernButton(btn_container, "Avvia Scraper", 
                                             lambda: self._run_scraper("giustizia", self.giustizia_mode_var.get()),
                                             width=180, height=45)
        self.giustizia_run_btn.pack(side=tk.LEFT, padx=5)
        
        self.giustizia_stop_btn = ModernButton(btn_container, "Ferma", 
                                              lambda: self._stop_scraper("giustizia"),
                                              width=100, height=45, bg=ModernStyle.ERROR)
        self.giustizia_stop_btn.pack(side=tk.LEFT, padx=5)
        self.giustizia_stop_btn.set_state("disabled")
    
    def _load_giustizia_terms(self):
        """Carica i termini di ricerca nella listbox."""
        self.giustizia_terms_listbox.delete(0, tk.END)
        terms = get_config_manager().get_giustizia_search_terms()
        for term in terms:
            self.giustizia_terms_listbox.insert(tk.END, term)
        self._update_giustizia_terms_count()
    
    def _save_giustizia_terms(self):
        """Salva i termini di ricerca dalla listbox."""
        terms = list(self.giustizia_terms_listbox.get(0, tk.END))
        get_config_manager().set_giustizia_search_terms(terms)
        self._update_giustizia_terms_count()
    
    def _update_giustizia_terms_count(self):
        """Aggiorna il contatore dei termini."""
        count = self.giustizia_terms_listbox.size()
        self.giustizia_terms_count.config(text=f"Totali: {count}")
    
    def _add_giustizia_term(self):
        """Aggiunge un nuovo termine di ricerca."""
        dialog = ModernInputDialog(self.root, "Aggiungi Termine", "Inserisci il termine di ricerca:")
        term = dialog.result
        
        if term and term.strip():
            term = term.strip()
            # Verifica se già esiste
            existing = list(self.giustizia_terms_listbox.get(0, tk.END))
            if term.lower() in [t.lower() for t in existing]:
                messagebox.showwarning("Duplicato", f"Il termine '{term}' esiste già.")
                return
            self.giustizia_terms_listbox.insert(tk.END, term)
            self._save_giustizia_terms()
    
    def _edit_giustizia_term(self):
        """Modifica il termine selezionato."""
        selection = self.giustizia_terms_listbox.curselection()
        if not selection:
            messagebox.showwarning("Nessuna Selezione", "Seleziona un termine da modificare.")
            return
        
        idx = selection[0]
        current_value = self.giustizia_terms_listbox.get(idx)
        
        dialog = ModernInputDialog(self.root, "Modifica Termine", 
                                  "Modifica il termine di ricerca:", initial_value=current_value)
        new_term = dialog.result
        
        if new_term and new_term.strip() != current_value:
            new_term = new_term.strip()
            self.giustizia_terms_listbox.delete(idx)
            self.giustizia_terms_listbox.insert(idx, new_term)
            self.giustizia_terms_listbox.selection_set(idx)
            self._save_giustizia_terms()
    
    def _remove_giustizia_term(self):
        """Rimuove il termine selezionato."""
        selection = self.giustizia_terms_listbox.curselection()
        if not selection:
            messagebox.showwarning("Nessuna Selezione", "Seleziona un termine da rimuovere.")
            return
        
        term = self.giustizia_terms_listbox.get(selection[0])
        if messagebox.askyesno("Conferma Rimozione", f"Rimuovere questo termine?\n\n{term}"):
            self.giustizia_terms_listbox.delete(selection[0])
            self._save_giustizia_terms()
        
    def _create_multi_tab(self, parent):
        """Crea il tab 'Esegui più di uno' con checkbox per selezione scraper."""
        from .styles import setup_mousewheel_scrolling
        
        # Canvas scrollabile per tutto il contenuto
        canvas = tk.Canvas(parent, bg=ModernStyle.BG_MEDIUM, highlightthickness=0)
        scrollbar = ttk.Scrollbar(parent, orient="vertical", command=canvas.yview)
        scrollable_frame = tk.Frame(canvas, bg=ModernStyle.BG_MEDIUM)
        
        scrollable_frame.bind(
            "<Configure>",
            lambda e: canvas.configure(scrollregion=canvas.bbox("all"))
        )
        
        canvas_window = canvas.create_window((0, 0), window=scrollable_frame, anchor="nw")
        
        def on_canvas_configure(event):
            canvas.itemconfig(canvas_window, width=event.width)
        canvas.bind("<Configure>", on_canvas_configure)
        
        canvas.configure(yscrollcommand=scrollbar.set)
        
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        
        # Bind mousewheel
        setup_mousewheel_scrolling(canvas, scrollable_frame)
        
        # Container dentro il frame scrollabile
        container = tk.Frame(scrollable_frame, bg=ModernStyle.BG_MEDIUM)
        container.pack(fill=tk.BOTH, expand=True, padx=20, pady=20)
        
        # Titolo
        tk.Label(container, text="Esegui più Scraper", font=ModernStyle.get_font(18, "bold"),
                bg=ModernStyle.BG_MEDIUM, fg=ModernStyle.TEXT_PRIMARY).pack(pady=(20, 10))
        
        tk.Label(container, text="Seleziona quali scraper eseguire in sequenza.",
                font=ModernStyle.get_font(11), bg=ModernStyle.BG_MEDIUM, 
                fg=ModernStyle.TEXT_SECONDARY).pack(pady=(0, 30))
        
        # Checkbox per selezione scraper
        self.multi_scraper_vars = {}
        
        checkbox_frame = tk.Frame(container, bg=ModernStyle.BG_MEDIUM)
        checkbox_frame.pack(pady=10)
        
        scrapers_info = [
            ("jamma", "Jamma", "jamma.jpg"),
            ("ontuscia", "Ontuscia", "ontuscia.jpg"),
            ("giustizia", "Giustizia Amministrativa", None)
        ]
        
        for scraper_id, scraper_name, logo_file in scrapers_info:
            frame = tk.Frame(checkbox_frame, bg=ModernStyle.BG_MEDIUM)
            frame.pack(fill=tk.X, pady=8)
            
            self.multi_scraper_vars[scraper_id] = tk.BooleanVar(value=True)
            
            cb = tk.Checkbutton(frame, text=f"  {scraper_name}", 
                               variable=self.multi_scraper_vars[scraper_id],
                               font=ModernStyle.get_font(12), bg=ModernStyle.BG_MEDIUM,
                               fg=ModernStyle.TEXT_PRIMARY, selectcolor=ModernStyle.BG_DARK,
                               activebackground=ModernStyle.BG_MEDIUM,
                               activeforeground=ModernStyle.TEXT_PRIMARY)
            cb.pack(side=tk.LEFT, padx=20)
        
        # Pulsanti selezione
        selection_btn_frame = tk.Frame(container, bg=ModernStyle.BG_MEDIUM)
        selection_btn_frame.pack(pady=15)
        
        ModernButton(selection_btn_frame, "Scegli tutti", self._select_all_scrapers, 
                    width=140, height=35, bg=ModernStyle.SUCCESS).pack(side=tk.LEFT, padx=5)
        ModernButton(selection_btn_frame, "Rimuovi selezione", self._deselect_all_scrapers, 
                    width=160, height=35, bg=ModernStyle.BG_LIGHT).pack(side=tk.LEFT, padx=5)
        
        # Statistiche
        self.stats_label = tk.Label(container, text="", font=ModernStyle.get_font(11),
                                   bg=ModernStyle.BG_MEDIUM, fg=ModernStyle.TEXT_SECONDARY)
        self.stats_label.pack(pady=20)
        self._update_stats()
        
        # Modalità
        mode_frame = tk.Frame(container, bg=ModernStyle.BG_MEDIUM)
        mode_frame.pack(pady=10)
        
        tk.Label(mode_frame, text="Modalità:", font=ModernStyle.get_font(11),
                bg=ModernStyle.BG_MEDIUM, fg=ModernStyle.TEXT_PRIMARY).pack(side=tk.LEFT)
        
        self.multi_mode_var = tk.StringVar(value="once")
        modes = [("Una Volta", "once"), ("Loop Continuo", "loop"), ("Storico (no email)", "storico")]
        for text, value in modes:
            rb = tk.Radiobutton(mode_frame, text=text, variable=self.multi_mode_var, value=value,
                               font=ModernStyle.get_font(10), bg=ModernStyle.BG_MEDIUM,
                               fg=ModernStyle.TEXT_PRIMARY, selectcolor=ModernStyle.BG_DARK,
                               activebackground=ModernStyle.BG_MEDIUM,
                               activeforeground=ModernStyle.TEXT_PRIMARY)
            rb.pack(side=tk.LEFT, padx=15)
        
        # Pulsanti
        multi_btn_container = tk.Frame(container, bg=ModernStyle.BG_MEDIUM)
        multi_btn_container.pack(pady=20)
        
        self.multi_run_btn = ModernButton(multi_btn_container, "Avvia Selezionati", 
                                         lambda: self._run_multi_scraper(),
                                         width=180, height=45)
        self.multi_run_btn.pack(side=tk.LEFT, padx=5)
        
        self.multi_stop_btn = ModernButton(multi_btn_container, "Ferma", 
                                          lambda: self._stop_scraper("multi"),
                                          width=100, height=45, bg=ModernStyle.ERROR)
        self.multi_stop_btn.pack(side=tk.LEFT, padx=5)
        self.multi_stop_btn.set_state("disabled")
        
        self.multi_status_label = tk.Label(container, text="Pronto", font=ModernStyle.get_font(11),
                                          bg=ModernStyle.BG_MEDIUM, fg=ModernStyle.SUCCESS)
        self.multi_status_label.pack()
        
    def _select_all_scrapers(self):
        """Seleziona tutti gli scraper."""
        for var in self.multi_scraper_vars.values():
            var.set(True)
            
    def _deselect_all_scrapers(self):
        """Deseleziona tutti gli scraper."""
        for var in self.multi_scraper_vars.values():
            var.set(False)
            
    def _run_multi_scraper(self):
        """Avvia gli scraper selezionati."""
        selected = [name for name, var in self.multi_scraper_vars.items() if var.get()]
        if not selected:
            messagebox.showwarning("Nessuna Selezione", "Seleziona almeno uno scraper da eseguire.")
            return
        
        self.stop_flags['multi'] = False
        mode = self.multi_mode_var.get()
        self.log(f"Avvio scraper multipli: {', '.join(selected)} in modalità {mode}...")
        
        # Aggiorna UI
        self.multi_run_btn.set_state("disabled")
        self.multi_stop_btn.set_state("normal")
        self.multi_status_label.config(text="In esecuzione...", fg=ModernStyle.WARNING)
        
        # Esegui in thread background
        thread = threading.Thread(target=self._multi_scraper_thread, args=(selected, mode), daemon=True)
        thread.start()
        
    def _update_stats(self):
        """Aggiorna le statistiche."""
        jamma_count = 0
        ontuscia_count = 0
        giustizia_terms = 0
        
        try:
            with open(get_config_manager().get_jamma_config().websites_file, 'r') as f:
                jamma_count = sum(1 for line in f if line.strip() and not line.startswith('#'))
        except:
            pass
            
        try:
            with open(get_config_manager().get_ontuscia_config().websites_file, 'r') as f:
                ontuscia_count = sum(1 for line in f if line.strip() and not line.startswith('#'))
        except:
            pass
            
        try:
            giustizia_terms = len(get_config_manager().get_giustizia_config().search_terms)
        except:
            pass
            
        self.stats_label.config(
            text=f"Jamma: {jamma_count} siti  •  Ontuscia: {ontuscia_count} siti  •  Giustizia: {giustizia_terms} termini"
        )
        
    def _stop_scraper(self, source: str):
        """Ferma lo scraper."""
        self.stop_flags[source] = True
        self.log(f"Richiesta interruzione scraper {source}...")
    
    def _run_scraper(self, source: str, mode: str):
        """Avvia lo scraper in un thread in background."""
        self.stop_flags[source] = False
        self.log(f"Avvio scraper {source} in modalità {mode}...")
        
        # Aggiorna UI
        if source == "jamma":
            self.jamma_tab.set_running(True)
        elif source == "ontuscia":
            self.ontuscia_tab.set_running(True)
        elif source == "giustizia":
            self.giustizia_run_btn.set_state("disabled")
            self.giustizia_stop_btn.set_state("normal")
            self.giustizia_status_label.config(text="In esecuzione...", fg=ModernStyle.WARNING)
        
        # Esegui in thread background
        thread = threading.Thread(target=self._scraper_thread, args=(source, mode), daemon=True)
        thread.start()
        
    def _scraper_thread(self, source: str, mode: str):
        """Thread in background per eseguire gli scraper."""
        try:
            from inviojammaontuscia.scrapers import JammaScraper, OntusciaScraper, GiustiziaScraper
            
            # Crea funzione di stop check per questo source
            def stop_check():
                return self.stop_flags.get(source, False)
            
            scrapers = []
            if source == 'jamma':
                scrapers.append(JammaScraper(stop_check=stop_check))
            elif source == 'ontuscia':
                scrapers.append(OntusciaScraper(stop_check=stop_check))
            elif source == 'giustizia':
                scrapers.append(GiustiziaScraper(stop_check=stop_check))
                
            storico = (mode == 'storico')
            
            if mode == 'loop':
                self.log("Modalità loop avviata. Usa 'Ferma' per interrompere.")
                from datetime import datetime
                import time
                from inviojammaontuscia.config import get_config_manager
                
                cm = get_config_manager()
                max_duration = cm.get_max_duration()
                interval_minutes = cm.get_scheduler_interval()
                
                start_time = datetime.now()
                while datetime.now() - start_time < max_duration and not stop_check():
                    for scraper in scrapers:
                        if stop_check():
                            break
                        self.log(f"Esecuzione {scraper.config.name}...")
                        scraper.run(storico=False)
                        if stop_check():
                            break
                    if not stop_check():
                        self.log(f"Attesa {interval_minutes} minuti...")
                        # Check stop flag during wait
                        for _ in range(interval_minutes * 60):
                            if stop_check():
                                break
                            time.sleep(1)
            else:
                for scraper in scrapers:
                    if stop_check():
                        break
                    self.log(f"Esecuzione {scraper.config.name}...")
                    scraper.run(storico=storico)
            
            if stop_check():
                self.log(f"Scraper {source} interrotto!")
            else:
                self.log(f"Scraper {source} completato!")
            
        except Exception as e:
            self.log(f"Errore: {e}")
            logging.exception("Errore scraper")
            
        finally:
            self.root.after(0, lambda: self._scraper_finished(source))
            
    def _multi_scraper_thread(self, selected: list, mode: str):
        """Thread in background per eseguire più scraper selezionati."""
        try:
            from inviojammaontuscia.scrapers import JammaScraper, OntusciaScraper, GiustiziaScraper
            
            # Crea funzione di stop check
            def stop_check():
                return self.stop_flags.get('multi', False)
            
            storico = (mode == 'storico')
            
            if mode == 'loop':
                self.log("Modalità loop avviata. Usa 'Ferma' per interrompere.")
                from datetime import datetime
                import time
                from inviojammaontuscia.config import get_config_manager
                
                cm = get_config_manager()
                max_duration = cm.get_max_duration()
                interval_minutes = cm.get_scheduler_interval()
                
                start_time = datetime.now()
                while datetime.now() - start_time < max_duration and not stop_check():
                    for scraper_name in selected:
                        if stop_check():
                            break
                        self.log(f"Esecuzione {scraper_name}...")
                        if scraper_name == 'jamma':
                            scraper = JammaScraper(stop_check=stop_check)
                        elif scraper_name == 'ontuscia':
                            scraper = OntusciaScraper(stop_check=stop_check)
                        elif scraper_name == 'giustizia':
                            scraper = GiustiziaScraper(stop_check=stop_check)
                        scraper.run(storico=False)
                        
                    if not stop_check():
                        self.log(f"Attesa {interval_minutes} minuti...")
                        for _ in range(interval_minutes * 60):
                            if stop_check():
                                break
                            time.sleep(1)
            else:
                for scraper_name in selected:
                    if stop_check():
                        break
                    self.log(f"Esecuzione {scraper_name}...")
                    if scraper_name == 'jamma':
                        scraper = JammaScraper(stop_check=stop_check)
                    elif scraper_name == 'ontuscia':
                        scraper = OntusciaScraper(stop_check=stop_check)
                    elif scraper_name == 'giustizia':
                        scraper = GiustiziaScraper(stop_check=stop_check)
                    scraper.run(storico=storico)
            
            if stop_check():
                self.log("Scraper multipli interrotti!")
            else:
                self.log("Scraper multipli completati!")
            
        except Exception as e:
            self.log(f"Errore: {e}")
            logging.exception("Errore scraper multipli")
            
        finally:
            self.root.after(0, lambda: self._scraper_finished('multi'))
            
    def _scraper_finished(self, source: str):
        """Chiamato quando lo scraper termina."""
        self.stop_flags[source] = False
        if source == "jamma":
            self.jamma_tab.set_running(False)
            self.jamma_tab.website_frame.load_websites()
        elif source == "ontuscia":
            self.ontuscia_tab.set_running(False)
            self.ontuscia_tab.website_frame.load_websites()
        elif source == "giustizia":
            self.giustizia_run_btn.set_state("normal")
            self.giustizia_stop_btn.set_state("disabled")
            self.giustizia_status_label.config(text="Pronto", fg=ModernStyle.SUCCESS)
        elif source == "multi":
            self.multi_run_btn.set_state("normal")
            self.multi_stop_btn.set_state("disabled")
            self.multi_status_label.config(text="Pronto", fg=ModernStyle.SUCCESS)
            # Ricarica le liste
            self.jamma_tab.website_frame.load_websites()
            self.ontuscia_tab.website_frame.load_websites()
        
        self._update_stats()
            
    def log(self, message: str):
        """Aggiunge un messaggio alla coda di log."""
        timestamp = datetime.now().strftime("%H:%M:%S")
        self.log_queue.put(f"[{timestamp}] {message}")
        
    def _poll_logs(self):
        """Poll della coda log e aggiornamento display."""
        while True:
            try:
                message = self.log_queue.get_nowait()
                self.log_text.config(state=tk.NORMAL)
                self.log_text.insert(tk.END, message + "\n")
                self.log_text.see(tk.END)
                self.log_text.config(state=tk.DISABLED)
            except queue.Empty:
                break
        self.root.after(100, self._poll_logs)
        
    def _clear_log(self):
        """Pulisce il display del log."""
        self.log_text.config(state=tk.NORMAL)
        self.log_text.delete(1.0, tk.END)
        self.log_text.config(state=tk.DISABLED)
        
    def _on_settings_saved(self):
        """Callback quando le impostazioni vengono salvate."""
        self.log("Impostazioni salvate e ricaricate")
        self._update_stats()
    
    def _refresh_fonts(self):
        """Aggiorna i font di tutta l'interfaccia."""
        def update_widget_fonts(widget):
            try:
                # Aggiorna il font del widget se supportato
                if hasattr(widget, 'configure'):
                    current_font = widget.cget('font')
                    if current_font:
                        # Mantieni il peso (bold/normal) ma cambia la dimensione
                        widget.configure(font=ModernStyle.get_font())
            except:
                pass
            
            # Aggiorna ricorsivamente i figli
            for child in widget.winfo_children():
                update_widget_fonts(child)
        
        # Aggiorna tutti i widget
        update_widget_fonts(self.root)
        self.log(f"Dimensione font aggiornata a {ModernStyle.current_font_size}")
        
    def _on_close(self):
        """Gestisce la chiusura della finestra."""
        if messagebox.askokcancel("Esci", "Sei sicuro di voler uscire?"):
            self.root.destroy()
            # Forza la chiusura del processo Python (chiude anche il terminale)
            os._exit(0)
            
    def run(self):
        """Avvia l'applicazione GUI."""
        self.log("Applicazione avviata. Pronto per lo scraping!")
        self.root.mainloop()
