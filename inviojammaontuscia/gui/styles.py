"""
Stili e utilità grafiche per l'applicazione GUI.
"""

import sys
import tkinter as tk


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
