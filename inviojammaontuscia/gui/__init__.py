"""
GUI Package per News Scraper.

Questo pacchetto contiene tutti i moduli dell'interfaccia grafica:
- styles: Stili e utilità grafiche
- components: Componenti riutilizzabili (pulsanti, dialog, etc.)
- website_list: Gestione lista siti web
- settings_frame: Pannello impostazioni
- scraper_tab: Tab per singolo scraper
- main_window: Finestra principale
"""

from .styles import ModernStyle, setup_mousewheel_scrolling
from .components import ModernButton, ModernInputDialog, LogHandler
from .website_list import WebsiteListFrame
from .settings_frame import SettingsFrame
from .scraper_tab import ScraperTab
from .main_window import NewsScraperGUI


def main():
    """Entry point per l'applicazione GUI."""
    app = NewsScraperGUI()
    app.run()


__all__ = [
    'ModernStyle',
    'setup_mousewheel_scrolling',
    'ModernButton',
    'ModernInputDialog',
    'LogHandler',
    'WebsiteListFrame',
    'SettingsFrame',
    'ScraperTab',
    'NewsScraperGUI',
    'main',
]
