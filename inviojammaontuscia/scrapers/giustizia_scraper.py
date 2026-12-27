"""
Giustizia Amministrativa scraper implementation.
Scrapes court decisions from giustizia-amministrativa.it
"""

import logging
from pathlib import Path
from typing import Optional, Set
from datetime import datetime

import requests
from tqdm import tqdm

from ..config import get_config_manager
from ..services.ai_processor import AIProcessor
from ..services.email_service import EmailService
from ..services.giustizia_client import (
    SearchError, search_decisions, fetch_decision_text, load_search_start, save_search_progress,
)

# Disable SSL warnings
import urllib3
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

logger = logging.getLogger(__name__)


class GiustiziaScraper:
    """
    Scraper for Giustizia Amministrativa court decisions.
    
    Searches for specific terms in court decisions and processes
    new decisions with AI before sending via email.
    """
    
    def __init__(self, stop_check: callable = None):
        """Initialize the Giustizia scraper."""
        self.config = get_config_manager().get_giustizia_config()
        self.stop_check = stop_check
        self.ai_processor = AIProcessor(get_config_manager().get_ai_config())
        self.email_service = EmailService(self.config.email_config)
        
        # Setup data directory
        self.data_folder = Path(self.config.data_folder)
        self.data_folder.mkdir(parents=True, exist_ok=True)
        self.processed_ids_file = self.data_folder / "processed_ids.txt"
        
        # Session for HTTP requests
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36',
            'Accept-Language': 'it-IT,it;q=0.9'
        })
        
    def should_stop(self) -> bool:
        """Check if the scraper should stop."""
        if self.stop_check:
            return self.stop_check()
        return False
        
    def load_processed_ids(self) -> Set[str]:
        """Load set of already processed decision IDs."""
        if not self.processed_ids_file.exists():
            return set()
        with open(self.processed_ids_file, 'r', encoding='utf-8') as f:
            return set(line.strip() for line in f if line.strip())
            
    def save_processed_id(self, decision_id: str) -> None:
        """Append a processed decision ID to the file."""
        with open(self.processed_ids_file, 'a', encoding='utf-8') as f:
            f.write(f"{decision_id}\n")
            
    def fetch_article_text(self, url: str) -> Optional[str]:
        """Fetch and clean article text from URL."""
        return fetch_decision_text(self.session, url, self.config.timeout)

    def search_term(self, search_term: str, year_filter: str = None, storico: bool = False) -> bool:
        """Search for decisions and process the ones that have not been seen."""
        processed_ids = self.load_processed_ids()
        try:
            decisions = search_decisions(
                self.session, search_term, year_filter, self.config.timeout,
                self.should_stop, self.config.search_interval_seconds,
            )
            if not decisions:
                tqdm.write(f"Nessun risultato per '{search_term}'")
                return True

            tqdm.write(f"Trovati {len(decisions)} risultati per '{search_term}'")
            with tqdm(decisions, desc=search_term) as progress:
                for decision_id, link in progress:
                    if self.should_stop():
                        tqdm.write("Scraper interrotto dall'utente")
                        return False

                    progress.set_description(f"{search_term} - {decision_id}")
                    if decision_id in processed_ids:
                        continue

                    if storico:
                        self.save_processed_id(decision_id)
                        processed_ids.add(decision_id)
                        tqdm.write(f"Salvato solo ID (storico): {decision_id}")
                        continue

                    article_text = self.fetch_article_text(link)
                    if not article_text:
                        continue
                    ai_result = self.ai_processor.create_article(article_text, self.config.prompt)
                    if ai_result and self.email_service.send_article(ai_result, link):
                        self.save_processed_id(decision_id)
                        processed_ids.add(decision_id)
                        tqdm.write(f"Processato: {decision_id}")
                    elif ai_result:
                        tqdm.write(f"Errore invio email per {decision_id}; riproverò al prossimo ciclo")

            return True
        except SearchError:
            raise
        except Exception as e:
            logger.exception(f"Error searching for '{search_term}': {e}")
            tqdm.write(f"Errore ricerca '{search_term}': {e}")
            return False

    def run(self, storico: bool = False) -> None:
        """
        Run the scraper for all configured search terms.
        
        Args:
            storico: If True, only record articles without sending emails.
        """
        search_terms = self.config.search_terms
        current_year = str(datetime.now().year)
        
        if not search_terms:
            logger.error("No search terms configured")
            return
            
        tqdm.write(f"Avvio ricerca Giustizia Amministrativa per {len(search_terms)} termini")
        
        start = 0 if storico else load_search_start(self.data_folder, search_terms, current_year)
        if start:
            tqdm.write(f"Riprendo la ricerca da '{search_terms[start]}'")
        for index in range(start, len(search_terms)):
            term = search_terms[index]
            if self.should_stop():
                return
            try:
                if not self.search_term(term, current_year, storico=storico):
                    return
            except SearchError as error:
                tqdm.write(f"Ricerca interrotta a '{term}': {error}. Riprenderò da qui al prossimo ciclo.")
                return
            if not storico:
                next_term = search_terms[index + 1] if index + 1 < len(search_terms) else search_terms[0]
                save_search_progress(self.data_folder, next_term, current_year)
