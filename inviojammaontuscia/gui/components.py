"""
Componenti grafici riutilizzabili.
"""

import tkinter as tk
import logging
import queue

from .styles import ModernStyle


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
