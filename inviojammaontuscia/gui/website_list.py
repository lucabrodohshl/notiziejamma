"""
Frame per la gestione della lista di siti web.
"""

import tkinter as tk
from tkinter import ttk, messagebox
from pathlib import Path

from .styles import ModernStyle
from .components import ModernButton, ModernInputDialog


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
