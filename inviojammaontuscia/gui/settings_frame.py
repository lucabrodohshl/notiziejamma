"""
Frame per le impostazioni dell'applicazione.
"""

import tkinter as tk
from tkinter import ttk, messagebox
from typing import Callable, List
import threading

from .styles import ModernStyle, setup_mousewheel_scrolling
from .components import ModernButton
from ..config import DEFAULT_AI_MODEL, EmailConfig, get_config_manager, ConfigManager
from ..services.email_service import EmailService


# Text-generation models from the Google AI Studio catalog (December 2026).
FALLBACK_MODELS = [
    "gemini-helium",
    "gemini-4-carbon",
    "gemini-4-neon",
    "gemini-4-hydrogen",
    "gemini-3.8-flash",
    "gemini-3.6-flash",
    "gemini-3.5-flash-lite",
    "gemini-3.1-flash-lite",
    "gemini-3.1-pro-preview",
    "gemini-3-flash-preview",
    "gemini-2.5-flash-lite",
    "gemini-flash-latest",
]


def fetch_available_models(api_key: str) -> List[str]:
    """
    Fetch available models from Google Generative AI API.
    
    Args:
        api_key: The Google API key.
        
    Returns:
        List of model names (without 'models/' prefix).
    """
    from google import genai

    multimedia = ("-tts", "-audio", "-image", "-live", "nano-banana", "-omni-", "-transcribe")
    with genai.Client(api_key=api_key.strip()) as client:
        models = {
            model.name.removeprefix("models/")
            for model in client.models.list()
            if model.name and "generateContent" in (model.supported_actions or [])
            and not any(marker in model.name.lower() for marker in multimedia)
        }
    return [model for model in FALLBACK_MODELS if model in models] + sorted(models.difference(FALLBACK_MODELS))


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
        self._create_giustizia_section()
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
                             bg=ModernStyle.BG_DARK, fg=ModernStyle.BG_LIGHT,
                             relief=tk.FLAT, padx=10, pady=4, cursor="hand2",
                             activebackground=ModernStyle.ACCENT,
                             command=decrease_font)
        minus_btn.pack(side=tk.LEFT, padx=2)
        
        plus_btn = tk.Button(font_frame, text="A+", font=ModernStyle.get_font(12, "bold"),
                            bg=ModernStyle.BG_DARK, fg=ModernStyle.BG_LIGHT,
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
        self.ai_api_key.configure(width=30)
        for label, command in (("Incolla", self._paste_api_key), ("Salva chiave", self._save_api_key)):
            tk.Button(self.ai_api_key.master, text=label, command=command,
                      font=ModernStyle.get_font(10), padx=8).pack(side=tk.LEFT, padx=(6, 0))
        paste_shortcut = "<Command-v>" if self.tk.call("tk", "windowingsystem") == "aqua" else "<Control-v>"
        self.ai_api_key.bind(paste_shortcut, self._paste_api_key)
        
        # Model dropdown
        self.ai_model, self.ai_model_refresh_btn = self._create_model_dropdown(parent)
        
        self.ai_retry_max_attempts = self._create_entry_field(parent, "Max Tentativi Retry:")
        self.ai_retry_min_wait = self._create_entry_field(parent, "Attesa Min Retry (sec):")
        self.ai_retry_max_wait = self._create_entry_field(parent, "Attesa Max Retry (sec):")

    def _paste_api_key(self, event=None):
        try:
            api_key = self.clipboard_get().strip()
        except tk.TclError:
            messagebox.showwarning("Appunti vuoti", "Copia prima la chiave API da Google AI Studio.")
        else:
            self.ai_api_key.delete(0, tk.END)
            self.ai_api_key.insert(0, api_key)
            self.ai_api_key.focus_set()
        return "break"

    def _save_api_key(self):
        api_key = self.ai_api_key.get().strip()
        if not api_key:
            messagebox.showwarning("Chiave mancante", "Inserisci la chiave API Google.")
            return
        try:
            self.config_manager.save_gemini_key(api_key)
        except (OSError, ValueError):
            messagebox.showerror("Errore", "Impossibile salvare la chiave nel file locale.")
        else:
            messagebox.showinfo("Chiave salvata", "Chiave salvata localmente. Premi Aggiorna per verificare i modelli disponibili.")
    
    def _create_model_dropdown(self, parent):
        """Crea un dropdown per la selezione del modello."""
        frame = tk.Frame(parent, bg=ModernStyle.BG_MEDIUM)
        frame.pack(fill=tk.X, pady=8)
        
        tk.Label(frame, text="Modello:", font=ModernStyle.get_font(14),
                bg=ModernStyle.BG_MEDIUM, fg=ModernStyle.TEXT_SECONDARY,
                width=25, anchor="w").pack(side=tk.LEFT)
        
        # Dropdown container
        dropdown_frame = tk.Frame(frame, bg=ModernStyle.BG_MEDIUM)
        dropdown_frame.pack(side=tk.LEFT, fill=tk.X, expand=True)
        
        # Style for combobox
        style = ttk.Style()
        style.configure('Model.TCombobox', 
                       fieldbackground=ModernStyle.BG_DARK,
                       background=ModernStyle.BG_DARK,
                       foreground=ModernStyle.BG_LIGHT)
        
        self.model_var = tk.StringVar()
        model_combo = ttk.Combobox(dropdown_frame, textvariable=self.model_var,
                                  font=ModernStyle.get_font(12), width=40,
                                  state='readonly', style='Model.TCombobox')
        model_combo['values'] = FALLBACK_MODELS
        model_combo.pack(side=tk.LEFT, fill=tk.X, expand=True)
        
        # Refresh button
        refresh_btn = tk.Button(dropdown_frame, text="Aggiorna", 
                               font=ModernStyle.get_font(10),
                               bg=ModernStyle.BG_DARK, fg=ModernStyle.BG_LIGHT,
                               relief=tk.FLAT, padx=10, pady=4, cursor="hand2",
                               activebackground=ModernStyle.ACCENT,
                               command=self._refresh_models)
        refresh_btn.pack(side=tk.LEFT, padx=(10, 0))
        
        return model_combo, refresh_btn
    
    def _refresh_models(self):
        """Aggiorna la lista dei modelli disponibili dall'API."""
        api_key = self.ai_api_key.get().strip()
        if not api_key:
            messagebox.showwarning("API Key Mancante", 
                                  "Inserisci prima la chiave API Google.")
            return
        
        # Show loading state
        self.ai_model_refresh_btn.config(text="Caricamento...", state=tk.DISABLED)
        
        def fetch_thread():
            try:
                models = fetch_available_models(api_key)
            except Exception as error:
                code = getattr(error, "code", None)
                if "leaked" in str(error).lower():
                    message = "Google ha bloccato questa chiave perché risulta esposta. Inserisci una nuova chiave."
                elif code in (401, 403):
                    message = f"Google ha rifiutato la chiave API (errore {code}). Verifica la chiave e il progetto in AI Studio."
                elif code == 429:
                    message = "Google ha segnalato un limite di utilizzo della API (429)."
                else:
                    message = "Impossibile collegarsi all'API Gemini. Verifica la connessione."
                self.after(0, lambda: self._model_fetch_error(message))
            else:
                self.after(0, lambda: self._update_model_list(models))
        
        thread = threading.Thread(target=fetch_thread, daemon=True)
        thread.start()

    def _model_fetch_error(self, message):
        self.ai_model_refresh_btn.config(text="Aggiorna", state=tk.NORMAL)
        messagebox.showerror("Errore Gemini", message)

    def _add_smtp_test_button(self, source, password_entry):
        button = tk.Button(password_entry.master, text="Verifica SMTP", font=ModernStyle.get_font(10), padx=8)
        button.configure(command=lambda: self._test_smtp(source, button))
        button.pack(side=tk.LEFT, padx=(6, 0))

    def _test_smtp(self, source, button):
        email_settings = self.config_manager.get(source, "email", default={})
        config = EmailConfig(
            smtp_server=email_settings.get("smtp_server", "smtp.gmail.com"),
            smtp_port=email_settings.get("smtp_port", 465),
            sender_email=getattr(self, f"{source}_sender_email").get().strip(),
            sender_password=getattr(self, f"{source}_sender_password").get().strip(),
        )
        button.configure(text="Verifica...", state=tk.DISABLED)

        def finish(success, message):
            button.configure(text="Verifica SMTP", state=tk.NORMAL)
            if success:
                messagebox.showinfo("SMTP", message)
            else:
                messagebox.showerror("Errore SMTP", message)

        def check():
            success, message = EmailService(config).test_authentication()
            self.after(0, lambda: finish(success, message))

        threading.Thread(target=check, daemon=True).start()
    
    def _update_model_list(self, models: List[str]):
        """Aggiorna la lista dei modelli nel dropdown."""
        current_value = self.model_var.get()
        if not models:
            self._model_fetch_error("Google non ha restituito modelli compatibili con la generazione di testo.")
            return
        self.ai_model['values'] = models
        
        # Keep current selection if it's in the new list
        if current_value in models:
            self.model_var.set(current_value)
        elif DEFAULT_AI_MODEL in models:
            self.model_var.set(DEFAULT_AI_MODEL)
        else:
            self.model_var.set("")
        
        self.ai_model_refresh_btn.config(text="Aggiorna", state=tk.NORMAL, fg=ModernStyle.BG_LIGHT, bg=ModernStyle.BG_DARK)
        messagebox.showinfo("Modelli Aggiornati", 
                           f"Trovati {len(models)} modelli disponibili.")
        
    def _create_jamma_section(self):
        parent = self.scrollable_frame
        self._create_section_header(parent, "Impostazioni Jamma")
        
        self.jamma_sender_email = self._create_entry_field(parent, "Email Mittente:")
        self.jamma_sender_password = self._create_entry_field(parent, "Password per app Gmail:", show="•")
        self._add_smtp_test_button("jamma", self.jamma_sender_password)
        self.jamma_receiver_email = self._create_entry_field(parent, "Email Destinatario:")
        self.jamma_subject_prefix = self._create_entry_field(parent, "Prefisso Oggetto:")
        self.jamma_prompt = self._create_text_field(parent, "Prompt AI:", height=8)
        self.jamma_timeout = self._create_entry_field(parent, "Timeout (secondi):")
        self.jamma_search_interval = self._create_entry_field(parent, "Pausa tra ricerche (sec):")
        self.jamma_keywords = self._create_text_field(parent, "Parole Chiave (una per riga):", height=4)
        
    def _create_ontuscia_section(self):
        parent = self.scrollable_frame
        self._create_section_header(parent, "Impostazioni Ontuscia")
        
        self.ontuscia_sender_email = self._create_entry_field(parent, "Email Mittente:")
        self.ontuscia_sender_password = self._create_entry_field(parent, "Password per app Gmail:", show="•")
        self._add_smtp_test_button("ontuscia", self.ontuscia_sender_password)
        self.ontuscia_receiver_email = self._create_entry_field(parent, "Email Destinatario:")
        self.ontuscia_subject_prefix = self._create_entry_field(parent, "Prefisso Oggetto:")
        self.ontuscia_prompt = self._create_text_field(parent, "Prompt AI:", height=8)
        self.ontuscia_timeout = self._create_entry_field(parent, "Timeout (secondi):")
        self.ontuscia_search_interval = self._create_entry_field(parent, "Pausa tra ricerche (sec):")
        self.ontuscia_keywords = self._create_text_field(parent, "Parole Chiave (una per riga):", height=4)
    
    def _create_giustizia_section(self):
        parent = self.scrollable_frame
        self._create_section_header(parent, "Impostazioni Giustizia Amministrativa")
        
        self.giustizia_sender_email = self._create_entry_field(parent, "Email Mittente:")
        self.giustizia_sender_password = self._create_entry_field(parent, "Password per app Gmail:", show="•")
        self._add_smtp_test_button("giustizia", self.giustizia_sender_password)
        self.giustizia_receiver_email = self._create_entry_field(parent, "Email Destinatario:")
        self.giustizia_subject_prefix = self._create_entry_field(parent, "Prefisso Oggetto:")
        self.giustizia_prompt = self._create_text_field(parent, "Prompt AI:", height=8)
        self.giustizia_timeout = self._create_entry_field(parent, "Timeout (secondi):")
        self.giustizia_search_interval = self._create_entry_field(parent, "Pausa tra ricerche (sec):")
        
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
        
        # Set model in dropdown
        current_model = ai.get("model", DEFAULT_AI_MODEL)
        current_values = list(self.ai_model['values'])
        if current_model not in current_values:
            current_values.insert(0, current_model)
            self.ai_model['values'] = current_values
        self.model_var.set(current_model)
        
        self.ai_retry_max_attempts.delete(0, tk.END)
        self.ai_retry_max_attempts.insert(0, str(ai.get("retry_max_attempts", 5)))
        self.ai_retry_min_wait.delete(0, tk.END)
        self.ai_retry_min_wait.insert(0, str(ai.get("retry_min_wait", 2.0)))
        self.ai_retry_max_wait.delete(0, tk.END)
        self.ai_retry_max_wait.insert(0, str(ai.get("retry_max_wait", 30.0)))
        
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
        self.jamma_search_interval.delete(0, tk.END)
        self.jamma_search_interval.insert(0, str(jamma.get("search_interval_seconds", 0)))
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
        self.ontuscia_search_interval.delete(0, tk.END)
        self.ontuscia_search_interval.insert(0, str(ontuscia.get("search_interval_seconds", 0)))
        self.ontuscia_keywords.delete("1.0", tk.END)
        self.ontuscia_keywords.insert("1.0", "\n".join(ontuscia.get("keywords", [])))
        
        # Giustizia
        giustizia = settings.get("giustizia", {})
        giustizia_email = giustizia.get("email", {})
        self.giustizia_sender_email.delete(0, tk.END)
        self.giustizia_sender_email.insert(0, giustizia_email.get("sender_email", ""))
        self.giustizia_sender_password.delete(0, tk.END)
        self.giustizia_sender_password.insert(0, giustizia_email.get("sender_password", ""))
        self.giustizia_receiver_email.delete(0, tk.END)
        self.giustizia_receiver_email.insert(0, giustizia_email.get("receiver_email", ""))
        self.giustizia_subject_prefix.delete(0, tk.END)
        self.giustizia_subject_prefix.insert(0, giustizia_email.get("subject_prefix", "Giustizia"))
        self.giustizia_prompt.delete("1.0", tk.END)
        self.giustizia_prompt.insert("1.0", giustizia.get("prompt", ""))
        self.giustizia_timeout.delete(0, tk.END)
        self.giustizia_timeout.insert(0, str(giustizia.get("timeout", 60)))
        self.giustizia_search_interval.delete(0, tk.END)
        self.giustizia_search_interval.insert(0, str(giustizia.get("search_interval_seconds", 3)))
        
        # Scheduler
        scheduler = settings.get("scheduler", {})
        self.scheduler_interval.delete(0, tk.END)
        self.scheduler_interval.insert(0, str(scheduler.get("interval_minutes", 1)))
        self.scheduler_max_hours.delete(0, tk.END)
        self.scheduler_max_hours.insert(0, str(scheduler.get("max_duration_hours", 8)))
        
    def _save_settings(self):
        """Salva i valori del form nel file delle impostazioni."""
        if not self.model_var.get().strip():
            messagebox.showwarning("Modello mancante", "Seleziona un modello Gemini dalle impostazioni AI.")
            return
        try:
            search_intervals = {
                "jamma": int(self.jamma_search_interval.get().strip() or 0),
                "ontuscia": int(self.ontuscia_search_interval.get().strip() or 0),
                "giustizia": int(self.giustizia_search_interval.get().strip() or 3),
            }
            if any(value < 0 for value in search_intervals.values()):
                raise ValueError("La pausa tra ricerche deve essere un numero di secondi maggiore o uguale a zero.")
            self.config_manager.settings["ai"] = {
                "google_api_key": self.ai_api_key.get().strip(),
                "model": self.model_var.get(),  # Get from StringVar
                "retry_max_attempts": int(self.ai_retry_max_attempts.get() or 5),
                "retry_min_wait": float(self.ai_retry_min_wait.get() or 2.0),
                "retry_max_wait": float(self.ai_retry_max_wait.get() or 30.0),
                "retry_multiplier": 2.0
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
                "search_interval_seconds": search_intervals["jamma"],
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
                "search_interval_seconds": search_intervals["ontuscia"],
                "keywords": ontuscia_keywords
            }
            
            # Preserve search_terms from existing settings
            existing_giustizia = self.config_manager.settings.get("giustizia", {})
            self.config_manager.settings["giustizia"] = {
                "email": {
                    "smtp_server": "smtp.gmail.com",
                    "smtp_port": 465,
                    "sender_email": self.giustizia_sender_email.get(),
                    "sender_password": self.giustizia_sender_password.get(),
                    "receiver_email": self.giustizia_receiver_email.get(),
                    "subject_prefix": self.giustizia_subject_prefix.get()
                },
                "prompt": self.giustizia_prompt.get("1.0", tk.END).strip(),
                "timeout": int(self.giustizia_timeout.get() or 60),
                "search_interval_seconds": search_intervals["giustizia"],
                "search_terms": existing_giustizia.get("search_terms", [])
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
