import os
import sys
import threading
import tkinter as tk
from tkinter import ttk, messagebox, scrolledtext
from pathlib import Path
from datetime import datetime
from typing import Optional, Callable, Dict, Any
import logging
import queue

try:
    from PIL import Image, ImageTk
    PIL_AVAILABLE = True
except ImportError:
    PIL_AVAILABLE = False
    print("Pillow non installato. I loghi non saranno visualizzati.")

# Add parent directory to path for imports
sys.path.insert(0, str(Path(__file__).parent))

from config import (
    JAMMA_CONFIG, ONTUSCIA_CONFIG, GIUSTIZIA_CONFIG,
    SCHEDULER_INTERVAL_MINUTES, MAX_DURATION,
    DATA_DIR, get_config_manager, ConfigManager
)

# Paths
LOGOS_DIR = DATA_DIR / "logos"


class ModernStyle:
    """Definizione colori e stili moderni."""
    
    # Colori
    BG_DARK = "#1a1a2e"
    BG_MEDIUM = "#16213e"
    BG_LIGHT = "#0f3460"
    ACCENT = "#e94560"
    ACCENT_HOVER = "#ff6b6b"
    TEXT_PRIMARY = "#ffffff"
    TEXT_SECONDARY = "#a0a0a0"
    SUCCESS = "#4ade80"
    WARNING = "#fbbf24"
    ERROR = "#ef4444"
    BORDER = "#2d3748"
    
    # Font
    FONT_FAMILY = "Segoe UI" if sys.platform == "win32" else "Helvetica Neue"
    FONT_FALLBACK = "Helvetica"
    
    # Dimensione font globale (modificabile)
    current_font_size = 16
    
    @classmethod
    def get_font(cls, size=None, weight="normal"):
        if size is None:
            size = cls.current_font_size
        return (cls.FONT_FAMILY, size, weight)


def setup_mousewheel_scrolling(canvas, scrollable_frame):
    """Configura lo scrolling con il mouse per un canvas."""
    def _on_mousewheel(event):
        if sys.platform == 'darwin':
            canvas.yview_scroll(-1 * event.delta, "units")
        else:
            canvas.yview_scroll(int(-1*(event.delta/120)), "units")
    
    def _bind_mousewheel(event):
        canvas.bind_all("<MouseWheel>", _on_mousewheel)
        if sys.platform == 'darwin':
            canvas.bind_all("<Button-4>", lambda e: canvas.yview_scroll(-1, "units"))
            canvas.bind_all("<Button-5>", lambda e: canvas.yview_scroll(1, "units"))
    
    def _unbind_mousewheel(event):
        canvas.unbind_all("<MouseWheel>")
        if sys.platform == 'darwin':
            canvas.unbind_all("<Button-4>")
            canvas.unbind_all("<Button-5>")
    
    # Bind quando il mouse entra/esce dal canvas o dal frame scrollabile
    canvas.bind("<Enter>", _bind_mousewheel)
    canvas.bind("<Leave>", _unbind_mousewheel)
    scrollable_frame.bind("<Enter>", _bind_mousewheel)
    scrollable_frame.bind("<Leave>", _unbind_mousewheel)


class LogHandler(logging.Handler):
    """Handler di logging personalizzato che invia i log a una coda per la GUI."""
    
    def __init__(self, log_queue: queue.Queue):
        super().__init__()
        self.log_queue = log_queue
        
    def emit(self, record):
        msg = self.format(record)
        self.log_queue.put(msg)


class ModernButton(tk.Canvas):
    """Pulsante moderno con effetti hover."""
    
    def __init__(self, parent, text, command=None, width=200, height=40, 
                 bg=None, hover_bg=None, fg=None, **kwargs):
        bg = bg or ModernStyle.ACCENT
        hover_bg = hover_bg or ModernStyle.ACCENT_HOVER
        fg = fg or ModernStyle.TEXT_PRIMARY
        
        parent_bg = ModernStyle.BG_DARK
        try:
            parent_bg = parent.cget('bg')
        except:
            pass
            
        super().__init__(parent, width=width, height=height, 
                        bg=parent_bg, highlightthickness=0, **kwargs)
        
        self.command = command
        self.bg_color = bg
        self.hover_color = hover_bg
        self.fg_color = fg
        self.text = text
        self.width = width
        self.height = height
        self._enabled = True
        
        self._draw()
        
        self.bind("<Enter>", self._on_enter)
        self.bind("<Leave>", self._on_leave)
        self.bind("<Button-1>", self._on_click)
        
    def _draw(self, color=None):
        self.delete("all")
        color = color or self.bg_color
        # Rettangolo arrotondato
        radius = 8
        self._create_rounded_rect(2, 2, self.width-2, self.height-2, radius, fill=color, outline="")
        self.create_text(self.width//2, self.height//2, text=self.text, 
                        fill=self.fg_color, font=ModernStyle.get_font(11, "bold"))
        
    def _create_rounded_rect(self, x1, y1, x2, y2, radius, **kwargs):
        points = [
            x1+radius, y1, x2-radius, y1, x2, y1, x2, y1+radius,
            x2, y2-radius, x2, y2, x2-radius, y2, x1+radius, y2,
            x1, y2, x1, y2-radius, x1, y1+radius, x1, y1
        ]
        return self.create_polygon(points, smooth=True, **kwargs)
        
    def _on_enter(self, e):
        if self._enabled:
            self._draw(self.hover_color)
            self.config(cursor="hand2")
        
    def _on_leave(self, e):
        if self._enabled:
            self._draw(self.bg_color)
        else:
            self._draw("#555555")
        
    def _on_click(self, e):
        if self._enabled and self.command:
            self.command()
            
    def set_state(self, state):
        if state == "disabled":
            self._enabled = False
            self._draw("#555555")
        else:
            self._enabled = True
            self._draw()


class WebsiteListFrame(tk.Frame):
    """Frame per visualizzare e gestire una lista di siti web."""
    
    def __init__(self, parent, title: str, websites_file: str):
        super().__init__(parent, bg=ModernStyle.BG_MEDIUM)
        self.websites_file = websites_file
        self.scraper_name = title.lower()  # 'jamma' o 'ontuscia'
        self.news_counts = {}  # Cache dei conteggi
        
        self._create_widgets()
        self.load_websites()
        
    def _create_widgets(self):
        # Header
        header = tk.Frame(self, bg=ModernStyle.BG_MEDIUM)
        header.pack(fill=tk.X, pady=(0, 10))
        
        tk.Label(header, text="Siti Web", font=ModernStyle.get_font(14, "bold"),
                bg=ModernStyle.BG_MEDIUM, fg=ModernStyle.TEXT_PRIMARY).pack(side=tk.LEFT)
        
        self.count_label = tk.Label(header, text="", font=ModernStyle.get_font(10),
                                   bg=ModernStyle.BG_MEDIUM, fg=ModernStyle.TEXT_SECONDARY)
        self.count_label.pack(side=tk.RIGHT)
        
        # Lista con scrollbar
        list_frame = tk.Frame(self, bg=ModernStyle.BG_DARK)
        list_frame.pack(fill=tk.BOTH, expand=True)
        
        scrollbar = ttk.Scrollbar(list_frame)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        
        self.listbox = tk.Listbox(
            list_frame, 
            yscrollcommand=scrollbar.set,
            selectmode=tk.SINGLE,
            width=50,
            height=8,
            font=ModernStyle.get_font(10),
            bg=ModernStyle.BG_DARK,
            fg=ModernStyle.TEXT_PRIMARY,
            selectbackground=ModernStyle.ACCENT,
            selectforeground=ModernStyle.TEXT_PRIMARY,
            highlightthickness=0,
            borderwidth=0,
            relief=tk.FLAT
        )
        self.listbox.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=1, pady=1)
        scrollbar.config(command=self.listbox.yview)
        
        # Pulsanti
        btn_frame = tk.Frame(self, bg=ModernStyle.BG_MEDIUM)
        btn_frame.pack(fill=tk.X, pady=(10, 0))
        
        ModernButton(btn_frame, "Aggiungi", self.add_website, width=100, height=32,
                    bg=ModernStyle.SUCCESS).pack(side=tk.LEFT, padx=(0, 5))
        ModernButton(btn_frame, "Modifica", self.edit_website, width=100, height=32,
                    bg=ModernStyle.WARNING).pack(side=tk.LEFT, padx=(0, 5))
        ModernButton(btn_frame, "Rimuovi", self.remove_website, width=100, height=32,
                    bg=ModernStyle.ERROR).pack(side=tk.LEFT, padx=(0, 5))
        ModernButton(btn_frame, "Attiva/Disattiva", self.toggle_comment, width=130, height=32,
                    bg=ModernStyle.BG_LIGHT).pack(side=tk.LEFT, padx=(0, 5))
        ModernButton(btn_frame, "Aggiorna", self.load_websites, width=100, height=32,
                    bg=ModernStyle.BG_LIGHT).pack(side=tk.LEFT)
        
    def _get_news_counts_file(self) -> Path:
        """Restituisce il percorso del file dei conteggi notizie."""
        return Path(self.websites_file).parent / self.scraper_name / "news_counts.json"
    
    def _load_news_counts(self) -> dict:
        """Carica i conteggi delle notizie dal file JSON."""
        counts_file = self._get_news_counts_file()
        try:
            if counts_file.exists():
                import json
                with open(counts_file, 'r') as f:
                    return json.load(f)
        except Exception:
            pass
        return {}
    
    def load_websites(self):
        """Carica i siti web dal file nella listbox."""
        self.listbox.delete(0, tk.END)
        self.news_counts = self._load_news_counts()
        
        try:
            with open(self.websites_file, 'r', encoding='utf-8') as f:
                for idx, line in enumerate(f):
                    line = line.strip()
                    if line:
                        # Aggiungi conteggio notizie se disponibile
                        count = self.news_counts.get(str(idx), 0)
                        if count > 0:
                            display_text = f"{line}  [{count} notizie]"
                        else:
                            display_text = line
                        
                        self.listbox.insert(tk.END, display_text)
                        if line.startswith('#'):
                            self.listbox.itemconfig(tk.END, fg=ModernStyle.TEXT_SECONDARY)
                        elif count > 0:
                            self.listbox.itemconfig(tk.END, fg=ModernStyle.SUCCESS)
        except FileNotFoundError:
            Path(self.websites_file).parent.mkdir(parents=True, exist_ok=True)
            Path(self.websites_file).touch()
            
        self._update_count()
        
    def save_websites(self):
        """Salva il contenuto della listbox nel file."""
        websites = self.listbox.get(0, tk.END)
        with open(self.websites_file, 'w', encoding='utf-8') as f:
            for website in websites:
                # Rimuovi il conteggio notizie prima di salvare
                clean_url = website.split('  [')[0] if '  [' in website else website
                f.write(clean_url + '\n')
        self._update_count()
        
    def add_website(self):
        """Aggiunge un nuovo sito web alla lista."""
        dialog = ModernInputDialog(self.winfo_toplevel(), "Aggiungi Sito Web", "Inserisci l'URL del sito:")
        url = dialog.result
        
        if url:
            url = url.strip()
            if not url.startswith(('http://', 'https://')):
                url = 'https://' + url
            self.listbox.insert(tk.END, url)
            self.save_websites()
            
    def edit_website(self):
        """Modifica il sito web selezionato."""
        selection = self.listbox.curselection()
        if not selection:
            messagebox.showwarning("Nessuna Selezione", "Seleziona un sito web da modificare.")
            return
            
        idx = selection[0]
        current_value = self.listbox.get(idx)
        # Rimuovi il conteggio notizie per l'editing
        clean_url = current_value.split('  [')[0] if '  [' in current_value else current_value
        
        # Passa il valore iniziale al dialog
        dialog = ModernInputDialog(self.winfo_toplevel(), "Modifica Sito Web", 
                                  "Modifica l'URL del sito:", initial_value=clean_url)
        new_url = dialog.result
        
        if new_url and new_url.strip() != clean_url:
            new_url = new_url.strip()
            self.listbox.delete(idx)
            self.listbox.insert(idx, new_url)
            if new_url.startswith('#'):
                self.listbox.itemconfig(idx, fg=ModernStyle.TEXT_SECONDARY)
            else:
                self.listbox.itemconfig(idx, fg=ModernStyle.TEXT_PRIMARY)
            self.listbox.selection_set(idx)
            self.save_websites()
    
    def remove_website(self):
        """Rimuove il sito web selezionato dalla lista."""
        selection = self.listbox.curselection()
        if not selection:
            messagebox.showwarning("Nessuna Selezione", "Seleziona un sito web da rimuovere.")
            return
            
        website = self.listbox.get(selection[0])
        if messagebox.askyesno("Conferma Rimozione", f"Rimuovere questo sito?\n\n{website}"):
            self.listbox.delete(selection[0])
            self.save_websites()
            
    def toggle_comment(self):
        """Attiva/disattiva il commento del sito selezionato."""
        selection = self.listbox.curselection()
        if not selection:
            messagebox.showwarning("Nessuna Selezione", "Seleziona un sito web da attivare/disattivare.")
            return
            
        idx = selection[0]
        website = self.listbox.get(idx)
        
        # Rimuovi il conteggio notizie per l'elaborazione
        clean_url = website.split('  [')[0] if '  [' in website else website
        
        if clean_url.startswith('#'):
            new_value = clean_url.lstrip('#').strip()
            fg = ModernStyle.TEXT_PRIMARY
        else:
            new_value = '# ' + clean_url
            fg = ModernStyle.TEXT_SECONDARY
            
        self.listbox.delete(idx)
        self.listbox.insert(idx, new_value)
        self.listbox.itemconfig(idx, fg=fg)
        self.listbox.selection_set(idx)
        self.save_websites()
        
    def _update_count(self):
        """Aggiorna il contatore dei siti web."""
        total = self.listbox.size()
        active = sum(1 for i in range(total) if not self.listbox.get(i).startswith('#'))
        self.count_label.config(text=f"Attivi: {active} / Totali: {total}")


class ModernInputDialog(tk.Toplevel):
    """Dialog di input moderno."""
    
    def __init__(self, parent, title, prompt, initial_value=""):
        super().__init__(parent)
        self.result = None
        
        self.title(title)
        self.configure(bg=ModernStyle.BG_DARK)
        self.geometry("400x150")
        self.resizable(False, False)
        self.transient(parent)
        self.grab_set()
        
        # Centra la finestra
        self.update_idletasks()
        x = parent.winfo_x() + (parent.winfo_width() - 400) // 2
        y = parent.winfo_y() + (parent.winfo_height() - 150) // 2
        self.geometry(f"+{x}+{y}")
        
        tk.Label(self, text=prompt, font=ModernStyle.get_font(11),
                bg=ModernStyle.BG_DARK, fg=ModernStyle.TEXT_PRIMARY).pack(pady=(20, 10))
        
        self.entry = tk.Entry(self, font=ModernStyle.get_font(11), width=40,
                             bg=ModernStyle.BG_LIGHT, fg=ModernStyle.TEXT_PRIMARY,
                             insertbackground=ModernStyle.TEXT_PRIMARY,
                             relief=tk.FLAT, highlightthickness=1,
                             highlightcolor=ModernStyle.ACCENT,
                             highlightbackground=ModernStyle.BORDER)
        self.entry.pack(pady=10, padx=20)
        
        # Inserisci valore iniziale se fornito
        if initial_value:
            self.entry.insert(0, initial_value)
            self.entry.select_range(0, tk.END)
        
        self.entry.focus_set()
        
        btn_frame = tk.Frame(self, bg=ModernStyle.BG_DARK)
        btn_frame.pack(pady=15)
        
        ModernButton(btn_frame, "Conferma", self._confirm, width=100, height=35).pack(side=tk.LEFT, padx=5)
        ModernButton(btn_frame, "Annulla", self._cancel, width=100, height=35, 
                    bg=ModernStyle.BG_LIGHT).pack(side=tk.LEFT, padx=5)
        
        self.entry.bind("<Return>", lambda e: self._confirm())
        self.entry.bind("<Escape>", lambda e: self._cancel())
        self.wait_window()
        
    def _confirm(self):
        self.result = self.entry.get()
        self.destroy()
        
    def _cancel(self):
        self.result = None
        self.destroy()


class SettingsFrame(tk.Frame):
    """Frame per modificare le impostazioni."""
    
    def __init__(self, parent, on_save: Callable):
        super().__init__(parent, bg=ModernStyle.BG_MEDIUM)
        self.on_save = on_save
        self.config_manager = get_config_manager()
        
        self._create_widgets()
        self._load_settings()
        
    def _create_widgets(self):
        # Canvas scrollabile per tutto il contenuto
        canvas_container = tk.Frame(self, bg=ModernStyle.BG_MEDIUM)
        canvas_container.pack(fill=tk.BOTH, expand=True)
        
        canvas = tk.Canvas(canvas_container, bg=ModernStyle.BG_MEDIUM, highlightthickness=0)
        scrollbar = ttk.Scrollbar(canvas_container, orient="vertical", command=canvas.yview)
        self.scrollable_frame = tk.Frame(canvas, bg=ModernStyle.BG_MEDIUM)
        
        self.scrollable_frame.bind(
            "<Configure>",
            lambda e: canvas.configure(scrollregion=canvas.bbox("all"))
        )
        
        # Configura la finestra del canvas per usare tutta la larghezza disponibile
        canvas_window = canvas.create_window((0, 0), window=self.scrollable_frame, anchor="nw")
        
        def on_canvas_configure(event):
            canvas.itemconfig(canvas_window, width=event.width)
        canvas.bind("<Configure>", on_canvas_configure)
        
        canvas.configure(yscrollcommand=scrollbar.set)
        
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        
        # Bind mousewheel per piattaforma
        setup_mousewheel_scrolling(canvas, self.scrollable_frame)
        
        # Sezioni (tutte dentro scrollable_frame)
        self._create_ai_section()
        self._create_jamma_section()
        self._create_ontuscia_section()
        self._create_scheduler_section()
        
        # Pulsanti alla fine del contenuto scrollabile
        btn_frame = tk.Frame(self.scrollable_frame, bg=ModernStyle.BG_MEDIUM)
        btn_frame.pack(fill=tk.X, pady=(30, 20))
        
        ModernButton(btn_frame, "Salva Impostazioni", self._save_settings, 
                    width=250, height=45).pack(pady=5)
        ModernButton(btn_frame, "Ripristina Default", self._reset_to_defaults, 
                    width=250, height=45, bg=ModernStyle.BG_LIGHT).pack(pady=5)
        
    def _create_section_header(self, parent, title: str):
        """Crea un header di sezione."""
        frame = tk.Frame(parent, bg=ModernStyle.BG_MEDIUM)
        frame.pack(fill=tk.X, pady=(20, 10))
        
        tk.Label(frame, text=title, font=ModernStyle.get_font(13, "bold"),
                bg=ModernStyle.BG_MEDIUM, fg=ModernStyle.ACCENT).pack(anchor="w")
        
        separator = tk.Frame(frame, bg=ModernStyle.BORDER, height=1)
        separator.pack(fill=tk.X, pady=(5, 0))
        
    def _create_entry_field(self, parent, label: str, show: str = None) -> tk.Entry:
        """Crea un campo di input con etichetta."""
        frame = tk.Frame(parent, bg=ModernStyle.BG_MEDIUM)
        frame.pack(fill=tk.X, pady=8)
        
        tk.Label(frame, text=label, font=ModernStyle.get_font(14),
                bg=ModernStyle.BG_MEDIUM, fg=ModernStyle.TEXT_SECONDARY,
                width=25, anchor="w").pack(side=tk.LEFT)
        
        entry = tk.Entry(frame, font=ModernStyle.get_font(14), width=50,
                        bg=ModernStyle.BG_DARK, fg=ModernStyle.TEXT_PRIMARY,
                        insertbackground=ModernStyle.TEXT_PRIMARY,
                        relief=tk.FLAT, highlightthickness=1,
                        highlightcolor=ModernStyle.ACCENT,
                        highlightbackground=ModernStyle.BORDER,
                        show=show)
        entry.pack(side=tk.LEFT, fill=tk.X, expand=True)
        return entry
        
    def _create_text_field(self, parent, label: str, height: int = 10) -> tk.Text:
        """Crea un campo di testo multilinea ridimensionabile con controlli font."""
        frame = tk.Frame(parent, bg=ModernStyle.BG_MEDIUM)
        frame.pack(fill=tk.BOTH, expand=True, pady=10)
        
        # Header con label e controlli font
        header = tk.Frame(frame, bg=ModernStyle.BG_MEDIUM)
        header.pack(fill=tk.X)
        
        tk.Label(header, text=label, font=ModernStyle.get_font(12),
                bg=ModernStyle.BG_MEDIUM, fg=ModernStyle.TEXT_SECONDARY,
                anchor="w").pack(side=tk.LEFT)
        
        # Pulsanti per dimensione font
        font_frame = tk.Frame(header, bg=ModernStyle.BG_MEDIUM)
        font_frame.pack(side=tk.RIGHT)
        
        def increase_font():
            current_size = text.cget('font').split()[1] if isinstance(text.cget('font'), str) else 14
            try:
                current_size = int(current_size)
            except:
                current_size = 14
            new_size = min(current_size + 2, 24)
            text.config(font=ModernStyle.get_font(new_size))
            
        def decrease_font():
            current_size = text.cget('font').split()[1] if isinstance(text.cget('font'), str) else 14
            try:
                current_size = int(current_size)
            except:
                current_size = 14
            new_size = max(current_size - 2, 10)
            text.config(font=ModernStyle.get_font(new_size))
        
        minus_btn = tk.Button(font_frame, text="A-", font=ModernStyle.get_font(12, "bold"),
                             bg=ModernStyle.BG_LIGHT, fg=ModernStyle.BG_LIGHT,
                             relief=tk.FLAT, padx=10, pady=4, cursor="hand2",
                             activebackground=ModernStyle.ACCENT,
                             command=decrease_font)
        minus_btn.pack(side=tk.LEFT, padx=2)
        
        plus_btn = tk.Button(font_frame, text="A+", font=ModernStyle.get_font(12, "bold"),
                            bg=ModernStyle.BG_LIGHT, fg=ModernStyle.BG_LIGHT,
                            relief=tk.FLAT, padx=10, pady=4, cursor="hand2",
                            activebackground=ModernStyle.ACCENT,
                            command=increase_font)
        plus_btn.pack(side=tk.LEFT, padx=2)
        
        # Container con scrollbar
        text_container = tk.Frame(frame, bg=ModernStyle.BG_DARK)
        text_container.pack(fill=tk.BOTH, expand=True, pady=(5, 0))
        
        scrollbar = ttk.Scrollbar(text_container)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        
        text = tk.Text(text_container, font=ModernStyle.get_font(14), width=60, height=height,
                      bg=ModernStyle.BG_DARK, fg=ModernStyle.TEXT_PRIMARY,
                      insertbackground=ModernStyle.TEXT_PRIMARY,
                      relief=tk.FLAT, highlightthickness=1,
                      highlightcolor=ModernStyle.ACCENT,
                      highlightbackground=ModernStyle.BORDER,
                      wrap=tk.WORD,
                      yscrollcommand=scrollbar.set)
        text.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.config(command=text.yview)
        
        return text
        
    def _create_ai_section(self):
        parent = self.scrollable_frame
        self._create_section_header(parent, "Impostazioni AI")
        
        self.ai_api_key = self._create_entry_field(parent, "Chiave API Google:", show="•")
        self.ai_model = self._create_entry_field(parent, "Modello:")
        self.ai_rate_limit = self._create_entry_field(parent, "Rate Limit (secondi):")
        
    def _create_jamma_section(self):
        parent = self.scrollable_frame
        self._create_section_header(parent, "Impostazioni Jamma")
        
        self.jamma_sender_email = self._create_entry_field(parent, "Email Mittente:")
        self.jamma_sender_password = self._create_entry_field(parent, "Password Mittente:", show="•")
        self.jamma_receiver_email = self._create_entry_field(parent, "Email Destinatario:")
        self.jamma_subject_prefix = self._create_entry_field(parent, "Prefisso Oggetto:")
        self.jamma_prompt = self._create_text_field(parent, "Prompt AI:", height=8)
        self.jamma_timeout = self._create_entry_field(parent, "Timeout (secondi):")
        self.jamma_keywords = self._create_text_field(parent, "Parole Chiave (una per riga):", height=4)
        
    def _create_ontuscia_section(self):
        parent = self.scrollable_frame
        self._create_section_header(parent, "Impostazioni Ontuscia")
        
        self.ontuscia_sender_email = self._create_entry_field(parent, "Email Mittente:")
        self.ontuscia_sender_password = self._create_entry_field(parent, "Password Mittente:", show="•")
        self.ontuscia_receiver_email = self._create_entry_field(parent, "Email Destinatario:")
        self.ontuscia_subject_prefix = self._create_entry_field(parent, "Prefisso Oggetto:")
        self.ontuscia_prompt = self._create_text_field(parent, "Prompt AI:", height=8)
        self.ontuscia_timeout = self._create_entry_field(parent, "Timeout (secondi):")
        self.ontuscia_keywords = self._create_text_field(parent, "Parole Chiave (una per riga):", height=4)
        
    def _create_scheduler_section(self):
        parent = self.scrollable_frame
        self._create_section_header(parent, "Impostazioni Scheduler")
        
        self.scheduler_interval = self._create_entry_field(parent, "Intervallo Controllo (minuti):")
        self.scheduler_max_hours = self._create_entry_field(parent, "Durata Massima (ore):")
        
    def _load_settings(self):
        """Carica le impostazioni correnti nel form."""
        settings = self.config_manager.settings
        
        # AI
        ai = settings.get("ai", {})
        self.ai_api_key.delete(0, tk.END)
        self.ai_api_key.insert(0, ai.get("google_api_key", ""))
        self.ai_model.delete(0, tk.END)
        self.ai_model.insert(0, ai.get("model", "gemini-2.5-flash"))
        self.ai_rate_limit.delete(0, tk.END)
        self.ai_rate_limit.insert(0, str(ai.get("rate_limit_delay", 1.0)))
        
        # Jamma
        jamma = settings.get("jamma", {})
        jamma_email = jamma.get("email", {})
        self.jamma_sender_email.delete(0, tk.END)
        self.jamma_sender_email.insert(0, jamma_email.get("sender_email", ""))
        self.jamma_sender_password.delete(0, tk.END)
        self.jamma_sender_password.insert(0, jamma_email.get("sender_password", ""))
        self.jamma_receiver_email.delete(0, tk.END)
        self.jamma_receiver_email.insert(0, jamma_email.get("receiver_email", ""))
        self.jamma_subject_prefix.delete(0, tk.END)
        self.jamma_subject_prefix.insert(0, jamma_email.get("subject_prefix", "Jamma"))
        self.jamma_prompt.delete("1.0", tk.END)
        self.jamma_prompt.insert("1.0", jamma.get("prompt", ""))
        self.jamma_timeout.delete(0, tk.END)
        self.jamma_timeout.insert(0, str(jamma.get("timeout", 60)))
        self.jamma_keywords.delete("1.0", tk.END)
        self.jamma_keywords.insert("1.0", "\n".join(jamma.get("keywords", [])))
        
        # Ontuscia
        ontuscia = settings.get("ontuscia", {})
        ontuscia_email = ontuscia.get("email", {})
        self.ontuscia_sender_email.delete(0, tk.END)
        self.ontuscia_sender_email.insert(0, ontuscia_email.get("sender_email", ""))
        self.ontuscia_sender_password.delete(0, tk.END)
        self.ontuscia_sender_password.insert(0, ontuscia_email.get("sender_password", ""))
        self.ontuscia_receiver_email.delete(0, tk.END)
        self.ontuscia_receiver_email.insert(0, ontuscia_email.get("receiver_email", ""))
        self.ontuscia_subject_prefix.delete(0, tk.END)
        self.ontuscia_subject_prefix.insert(0, ontuscia_email.get("subject_prefix", "Ontuscia"))
        self.ontuscia_prompt.delete("1.0", tk.END)
        self.ontuscia_prompt.insert("1.0", ontuscia.get("prompt", ""))
        self.ontuscia_timeout.delete(0, tk.END)
        self.ontuscia_timeout.insert(0, str(ontuscia.get("timeout", 60)))
        self.ontuscia_keywords.delete("1.0", tk.END)
        self.ontuscia_keywords.insert("1.0", "\n".join(ontuscia.get("keywords", [])))
        
        # Scheduler
        scheduler = settings.get("scheduler", {})
        self.scheduler_interval.delete(0, tk.END)
        self.scheduler_interval.insert(0, str(scheduler.get("interval_minutes", 1)))
        self.scheduler_max_hours.delete(0, tk.END)
        self.scheduler_max_hours.insert(0, str(scheduler.get("max_duration_hours", 8)))
        
    def _save_settings(self):
        """Salva i valori del form nel file delle impostazioni."""
        try:
            self.config_manager.settings["ai"] = {
                "google_api_key": self.ai_api_key.get(),
                "model": self.ai_model.get(),
                "rate_limit_delay": float(self.ai_rate_limit.get() or 1.0)
            }
            
            jamma_keywords = [k.strip() for k in self.jamma_keywords.get("1.0", tk.END).strip().split("\n") if k.strip()]
            self.config_manager.settings["jamma"] = {
                "email": {
                    "smtp_server": "smtp.gmail.com",
                    "smtp_port": 465,
                    "sender_email": self.jamma_sender_email.get(),
                    "sender_password": self.jamma_sender_password.get(),
                    "receiver_email": self.jamma_receiver_email.get(),
                    "subject_prefix": self.jamma_subject_prefix.get()
                },
                "prompt": self.jamma_prompt.get("1.0", tk.END).strip(),
                "timeout": int(self.jamma_timeout.get() or 60),
                "keywords": jamma_keywords,
                "sites_no_keywords": self.config_manager.get("jamma", "sites_no_keywords", default=[])
            }
            
            ontuscia_keywords = [k.strip() for k in self.ontuscia_keywords.get("1.0", tk.END).strip().split("\n") if k.strip()]
            self.config_manager.settings["ontuscia"] = {
                "email": {
                    "smtp_server": "smtp.gmail.com",
                    "smtp_port": 465,
                    "sender_email": self.ontuscia_sender_email.get(),
                    "sender_password": self.ontuscia_sender_password.get(),
                    "receiver_email": self.ontuscia_receiver_email.get(),
                    "subject_prefix": self.ontuscia_subject_prefix.get()
                },
                "prompt": self.ontuscia_prompt.get("1.0", tk.END).strip(),
                "timeout": int(self.ontuscia_timeout.get() or 60),
                "keywords": ontuscia_keywords
            }
            
            self.config_manager.settings["scheduler"] = {
                "interval_minutes": int(self.scheduler_interval.get() or 1),
                "max_duration_hours": int(self.scheduler_max_hours.get() or 8)
            }
            
            self.config_manager.save_settings()
            ConfigManager.reset_instance()
            
            messagebox.showinfo("Impostazioni Salvate", "Tutte le impostazioni sono state salvate con successo!")
            self.on_save()
            
        except ValueError as e:
            messagebox.showerror("Valore Non Valido", f"Controlla i valori inseriti:\n{e}")
        except Exception as e:
            messagebox.showerror("Errore", f"Impossibile salvare le impostazioni:\n{e}")
            
    def _reset_to_defaults(self):
        """Ripristina le impostazioni predefinite."""
        if messagebox.askyesno("Ripristina Impostazioni", "Sei sicuro di voler ripristinare tutte le impostazioni ai valori predefiniti?"):
            self.config_manager.settings = self.config_manager._get_defaults()
            self.config_manager.save_settings()
            self._load_settings()
            messagebox.showinfo("Impostazioni Ripristinate", "Tutte le impostazioni sono state ripristinate ai valori predefiniti.")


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
                             bg=ModernStyle.BG_LIGHT, fg=ModernStyle.BG_LIGHT,
                             relief=tk.FLAT, padx=12, pady=4, cursor="hand2",
                             activebackground=None,
                             command=decrease_global_font)
        minus_btn.pack(side=tk.LEFT, padx=3)
        
        plus_btn = tk.Button(font_control_frame, text="A+", font=ModernStyle.get_font(14, "bold"),
                            bg=ModernStyle.BG_LIGHT, fg=ModernStyle.BG_LIGHT,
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
        container = tk.Frame(parent, bg=ModernStyle.BG_MEDIUM)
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
        container = tk.Frame(parent, bg=ModernStyle.BG_MEDIUM)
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


def main():
    """Entry point per l'applicazione GUI."""
    app = NewsScraperGUI()
    app.run()


if __name__ == "__main__":
    main()
