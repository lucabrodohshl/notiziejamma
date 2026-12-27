"""
Giustizia Amministrativa scraper implementation.
Scrapes court decisions from giustizia-amministrativa.it
"""

import re
import logging
from pathlib import Path
from typing import List, Optional, Set
from datetime import datetime

import requests
from bs4 import BeautifulSoup
from tqdm import tqdm

from ..config import get_config_manager
from ..services.ai_processor import AIProcessor
from ..services.email_service import EmailService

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
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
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
        try:
            response = self.session.get(url, verify=False, timeout=self.config.timeout)
            response.raise_for_status()
            soup = BeautifulSoup(response.content, 'html.parser')
            return soup.get_text(separator=' ', strip=True)
        except requests.exceptions.RequestException as e:
            logger.warning(f"Error fetching article: {e}")
            return None
            
    def search_term(self, search_term: str, year_filter: str = None, storico: bool = False) -> None:
        """
        Search for a specific term in court decisions.
        
        Args:
            search_term: The term to search for.
            year_filter: Optional year to filter results.
        """
        search_page_url = "https://www.giustizia-amministrativa.it/web/guest/dcsnprr"
        
        processed_ids = self.load_processed_ids()
        
        try:
            # Fetch search page
            response = self.session.get(
                search_page_url, 
                verify=False, 
                timeout=self.config.timeout
            )
            response.raise_for_status()
            
            soup = BeautifulSoup(response.content, 'html.parser')
            form = soup.find('form', {'name': '_decisioni_pareri_web_DecisioniPareriWebPortlet_INSTANCE_XKc17mrB8J10_fm2'})
            
            if not form:
                logger.warning("Search form not found")
                return
                
            action_url = form.get('action')
            
            # Build form payload
            payload = {
                element.get('name'): element.get('value', '') 
                for element in form.find_all(['input', 'select']) 
                if element.get('name')
            }
            
            # Set search parameters
            payload['_decisioni_pareri_web_DecisioniPareriWebPortlet_INSTANCE_XKc17mrB8J10_searchtextProvvedimenti'] = search_term
            payload['_decisioni_pareri_web_DecisioniPareriWebPortlet_INSTANCE_XKc17mrB8J10_findBtn'] = 'true'
            payload['_decisioni_pareri_web_DecisioniPareriWebPortlet_INSTANCE_XKc17mrB8J10_numeroProvvedimenti'] = ''
            payload['_decisioni_pareri_web_DecisioniPareriWebPortlet_INSTANCE_XKc17mrB8J10_pageSize'] = '60'
            
            if year_filter:
                payload['_decisioni_pareri_web_DecisioniPareriWebPortlet_INSTANCE_XKc17mrB8J10_DataYearItem'] = year_filter
                
            # Submit search
            search_response = self.session.post(
                action_url, 
                data=payload, 
                headers={'Referer': search_page_url}, 
                verify=False,
                timeout=self.config.timeout
            )
            search_response.raise_for_status()
            
            # Parse results
            results_soup = BeautifulSoup(search_response.content, 'html.parser')
            result_articles = results_soup.find_all('article', class_='ricerca--item')
            
            if not result_articles:
                tqdm.write(f"Nessun risultato per '{search_term}'")
                return
                
            tqdm.write(f"Trovati {len(result_articles)} risultati per '{search_term}'")
            
            pbar = tqdm(result_articles, desc=search_term)
            for article in pbar:
                if self.should_stop():
                    tqdm.write("Scraper interrotto dall'utente")
                    return
                    
                # Extract decision ID
                title_tag = article.find('a', class_='visualizza-provvedimento-h')
                decision_id = "N/A"
                
                if title_tag:
                    title_text = title_tag.text.strip()
                    id_match = re.match(r"(\d+)", title_text)
                    if id_match:
                        decision_id = id_match.group(1)
                        
                pbar.set_description(f"{search_term} - {decision_id}")
                
                # Skip if already processed
                if decision_id in processed_ids:
                    continue
                    
                # Extract link
                link = None
                if title_tag and title_tag.has_attr('onclick'):
                    match = re.search(r'"(https?://[^"]*)"', title_tag['onclick'])
                    if match:
                        link = match.group(1)
                        
                if link and decision_id != "N/A":
                    if storico:
                        self.save_processed_id(decision_id)
                        tqdm.write(f"Salvato solo ID (storico): {decision_id}")
                    else:
                        # Fetch and process article
                        article_text = self.fetch_article_text(link)
                        if article_text:
                            ai_result = self.ai_processor.create_article(
                                article_text,
                                self.config.prompt
                            )
                            if ai_result:
                                try:
                                    self.email_service.send_article(ai_result, link)
                                    self.save_processed_id(decision_id)
                                    tqdm.write(f"Processato: {decision_id}")
                                except Exception as e:
                                    tqdm.write(f"Errore invio email: {e}")
                                
        except Exception as e:
            logger.exception(f"Error searching for '{search_term}': {e}")
            tqdm.write(f"Errore: {e}")
            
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
        
        for term in search_terms:
            if self.should_stop():
                tqdm.write("Scraper interrotto dall'utente")
                return
            self.search_term(term, current_year, storico=storico)
