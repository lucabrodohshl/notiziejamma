import difflib
import html
import json
import logging
import os
import re
import time
from abc import ABC, abstractmethod
from pathlib import Path
from typing import List, Optional, Set, Tuple
from urllib.parse import urljoin, urlparse

from bs4 import BeautifulSoup
from tqdm import tqdm

from ..config import ScraperConfig, get_config_manager
from ..services.ai_processor import AIProcessor
from ..services.email_service import EmailService
from ..services.http_client import HttpClient
from ..services.pending_mail import PendingMail


logger = logging.getLogger(__name__)


class BaseScraper(ABC):
    """
    Abstract base class for news scrapers.
    
    Provides common functionality for:
    - Fetching and parsing HTML
    - Comparing HTML for changes
    - Extracting news links
    - Processing with AI
    - Sending emails
    """
    
    def __init__(self, config: ScraperConfig, stop_check: callable = None):
        """
        Initialize the scraper.
        
        Args:
            config: Configuration for this scraper.
            stop_check: Optional callback that returns True if scraper should stop.
        """
        self.config = config
        self.stop_check = stop_check
        self.http_client = HttpClient(timeout=config.timeout)
        self.ai_processor = AIProcessor(get_config_manager().get_ai_config())
        self.email_service = EmailService(config.email_config)
        
        # Ensure data directories exist
        self._setup_directories()
        
    def _setup_directories(self) -> None:
        """Create necessary data directories."""
        data_folder = Path(self.config.data_folder)
        
        directories = [
            data_folder,
            data_folder / "old_html",
            data_folder / "diff",
            data_folder / "checkpoints_novita",
        ]
        
        for directory in directories:
            directory.mkdir(parents=True, exist_ok=True)
            
    def should_stop(self) -> bool:
        """Check if the scraper should stop."""
        if self.stop_check:
            return self.stop_check()
        return False
            
    def load_websites(self) -> List[str]:
        """
        Load the list of websites to scrape.
        
        Returns:
            List of website URLs.
        """
        try:
            with open(self.config.websites_file, "r", encoding="utf-8") as f:
                return [line.strip() for line in f if line.strip()]
        except FileNotFoundError:
            logger.error(f"Websites file not found: {self.config.websites_file}")
            return []
            
    def get_checkpoint_path(self, index: int) -> Path:
        """Get the checkpoint file path for a website index."""
        return Path(self.config.data_folder) / "checkpoints_novita" / f"{index + 1}.txt"
    
    def get_news_counts_path(self) -> Path:
        """Get the news counts JSON file path."""
        return Path(self.config.data_folder) / "news_counts.json"
    
    def load_news_counts(self) -> dict:
        """Load the news counts from JSON file."""
        path = self.get_news_counts_path()
        try:
            if path.exists():
                return json.loads(path.read_text())
        except Exception:
            pass
        return {}
    
    def save_news_count(self, index: int, count: int) -> None:
        """
        Save the news count for a website.
        
        Args:
            index: The website index.
            count: The number of news found.
        """
        counts = self.load_news_counts()
        counts[str(index)] = count
        path = self.get_news_counts_path()
        path.write_text(json.dumps(counts, indent=2))
        
    def get_old_html_path(self, index: int) -> Path:
        """Get the old HTML file path for a website index."""
        return Path(self.config.data_folder) / "old_html" / f"web{index}.txt"
        
    def get_diff_path(self, index: int) -> Path:
        """Get the diff file path for a website index."""
        return Path(self.config.data_folder) / "diff" / f"web{index}.txt"
        
    def load_checkpoint(self, index: int) -> str:
        """
        Load the checkpoint for a website.
        
        Args:
            index: The website index.
            
        Returns:
            The checkpoint value, or empty string if not found.
        """
        path = self.get_checkpoint_path(index)
        
        if not path.exists():
            path.write_text("")
            return ""
            
        return path.read_text().strip()
        
    def save_checkpoint(self, index: int, value: str) -> None:
        """
        Save a checkpoint for a website.
        
        Args:
            index: The website index.
            value: The checkpoint value to save.
        """
        path = self.get_checkpoint_path(index)
        path.write_text(value)
        
    def load_old_html(self, index: int) -> str:
        """
        Load the previously saved HTML for a website.
        
        Args:
            index: The website index.
            
        Returns:
            The old HTML content, or empty string if not found.
        """
        path = self.get_old_html_path(index)
        
        try:
            return path.read_text(encoding="utf-8")
        except FileNotFoundError:
            return ""
            
    def save_html(self, index: int, html_content: str) -> None:
        """
        Save the current HTML for comparison later.
        
        Args:
            index: The website index.
            html_content: The HTML content to save.
        """
        path = self.get_old_html_path(index)
        path.write_text(html_content, encoding="utf-8")
        
    def save_diff(self, index: int, diff_content: str) -> None:
        """
        Save the diff for debugging purposes.
        
        Args:
            index: The website index.
            diff_content: The diff content to save.
        """
        path = self.get_diff_path(index)
        path.write_text(diff_content, encoding="utf-8")
        
    @staticmethod
    def get_html_diff(old_html: str, new_html: str) -> str:
        """
        Compare two HTML strings and return the differences.
        
        Args:
            old_html: The previous HTML content.
            new_html: The current HTML content.
            
        Returns:
            A string containing only the new/changed lines.
        """
        old_lines = old_html.splitlines()
        new_lines = new_html.splitlines()
        
        diff = difflib.ndiff(old_lines, new_lines)
        changes = [line[2:] for line in diff if line.startswith('+ ')]
        
        return "\n".join(changes)
        
    @staticmethod
    def has_vue_news_component(html_content: str) -> bool:
        """
        Check if the HTML contains a Vue.js news component.
        
        Args:
            html_content: The HTML content to check.
            
        Returns:
            True if a Vue news component is found.
        """
        return '<explore-info' in html_content and ':contents="[' in html_content
        
    @staticmethod
    def extract_news_from_vue_component(html_content: str) -> List[Tuple[str, str]]:
        """
        Extract news items from a Vue.js component.
        
        Args:
            html_content: The HTML content containing the Vue component.
            
        Returns:
            List of (title, url) tuples.
        """
        soup = BeautifulSoup(html_content, "html.parser")
        
        explore_info = soup.find("explore-info")
        if not explore_info:
            return []
            
        contents_raw = explore_info.get(":contents")
        if not contents_raw:
            return []
            
        # Unescape HTML entities
        contents_unescaped = html.unescape(contents_raw)
        
        try:
            contents_json = json.loads(contents_unescaped)
        except json.JSONDecodeError as e:
            logger.warning(f"Failed to parse Vue component JSON: {e}")
            return []
            
        news_urls = []
        for item in contents_json:
            url = item.get("share_url")
            title = item.get("title", "")
            if url:
                news_urls.append((title, url))
                
        return news_urls
        
    @staticmethod
    def extract_news_id(url: str) -> Optional[str]:
        """
        Extract news ID from a URL.
        
        Args:
            url: The news URL.
            
        Returns:
            The news ID, or None if not found.
        """
        parts = url.split('/notizie/')
        if len(parts) > 1:
            id_and_slug = parts[1]
            return id_and_slug.split('/')[0]
        return None
        
    def extract_links_from_diff(
        self, 
        diff: str, 
        base_url: str
    ) -> List[Tuple[str, str]]:
        """
        Extract links from an HTML diff.
        
        Args:
            diff: The HTML diff content.
            base_url: The base URL for resolving relative links.
            
        Returns:
            List of (title, url) tuples.
        """
        diff_html = BeautifulSoup(diff, "html.parser")
        found_links: Set[str] = set()
        news_links: List[Tuple[str, str]] = []
        
        try:
            all_links = diff_html.find_all("a", href=True)
        except Exception as e:
            logger.warning(f"Error extracting links: {e}")
            return []
            
        for tag in all_links:
            href = tag.get("href", "")
            full_url = urljoin(base_url, href)
            
            if full_url not in found_links:
                found_links.add(full_url)
                title = tag.get_text(strip=True) or "NO"
                news_links.append((title, full_url))
                
        return news_links
        
    def check_keywords_in_diff(self, diff: str) -> bool:
        """
        Check if the diff contains any of the configured keywords.
        
        Args:
            diff: The diff content to check.
            
        Returns:
            True if any keyword is found.
        """
        for keyword in self.config.keywords:
            if keyword in diff:
                return True
        return False
        
    @abstractmethod
    def get_website_name(self, url: str) -> str:
        """
        Get a display name for a website.
        
        Args:
            url: The website URL.
            
        Returns:
            A human-readable name.
        """
        pass
        
    @abstractmethod
    def extract_news_links(
        self, 
        website: str,
        html_content: str,
        diff: str,
        checkpoint: str,
        index: int
    ) -> List[Tuple[str, str]]:
        """
        Extract news links from a website.
        
        Args:
            website: The website URL.
            html_content: The current HTML content.
            diff: The diff from the previous version.
            checkpoint: The current checkpoint value.
            index: The website index.
            
        Returns:
            List of (news_id, url) tuples for new articles.
        """
        pass
        
    def process_website(
        self, 
        website: str, 
        index: int,
        storico: bool = False
    ) -> None:
        """
        Process a single website for new articles.
        
        Args:
            website: The website URL to process.
            index: The website index.
            storico: If True, only record articles without sending emails.
        """
        pending = PendingMail(self.config.data_folder, website)
        with pending.lock:
            pending.load()
            checkpoint = self.load_checkpoint(index)
            response = self.http_client.get(website)
            if response:
                new_html_str = str(BeautifulSoup(response.content, "html.parser"))
                diff = self.get_html_diff(self.load_old_html(index), new_html_str)
                news_links = self.extract_news_links(
                    website, response.text, diff, checkpoint, index
                )

                # Persist the new work before advancing either discovery checkpoint.
                if not storico:
                    pending.add(url for _, url in news_links)
                if news_links and self.has_vue_news_component(response.text):
                    self.save_checkpoint(index, news_links[0][0])
                self.save_html(index, new_html_str)
                self.save_diff(index, diff)
                self.save_news_count(index, len(news_links))
                tqdm.write(f"Trovate {len(news_links)} notizie per {self.get_website_name(website)}")

            if storico:
                return
            if pending.articles:
                tqdm.write(f"{len(pending.articles)} email da inviare per {self.get_website_name(website)}")
            for news_url in tqdm(list(pending.articles), position=1, leave=False):
                if self.should_stop():
                    tqdm.write("Elaborazione articoli interrotta")
                    return
                if self.process_article(news_url, pending):
                    pending.complete(news_url)

    def process_article(self, url: str, pending: Optional[PendingMail] = None) -> bool:
        """Prepare and send an article, retaining it in the queue on failure."""
        article = pending.articles.get(url) if pending else None
        if not article:
            response = self.http_client.get(url)
            if not response:
                return False
            article_html = BeautifulSoup(response.content, "html.parser")
            article = self.ai_processor.create_article(str(article_html), self.config.prompt)
            if not article:
                tqdm.write(f"Elaborazione articolo non riuscita: {url}")
                return False
            if pending:
                pending.remember(url, article)

        if self.email_service.send_article(article, url):
            tqdm.write(f"Email inviata: {url}")
            return True
        tqdm.write(f"Email in attesa di invio: {url}")
        return False

    def run(self, storico: bool = False) -> None:
        """
        Run the scraper on all configured websites.
        
        Args:
            storico: If True, only record articles without sending emails.
        """
        websites = self.load_websites()
        
        if not websites:
            logger.error("No websites to process")
            return
            
        pbar = tqdm(enumerate(websites), total=len(websites))
        
        first_search = True
        for i, website in pbar:
            # Check if we should stop
            if self.should_stop():
                tqdm.write("Scraper interrotto dall'utente")
                pbar.close()
                return
                
            # Skip commented websites
            if website.startswith('#'):
                tqdm.write(f"Skipping {website} (commented out)")
                continue
                
            if not first_search:
                for _ in range(max(0, self.config.search_interval_seconds)):
                    if self.should_stop():
                        pbar.close()
                        return
                    time.sleep(1)
                if self.should_stop():
                    pbar.close()
                    return
            first_search = False
            pbar.set_description(self.get_website_name(website))
            
            try:
                self.process_website(website, i, storico)
            except Exception as e:
                tqdm.write(f"Error processing {website}: {e}")
                logger.exception(f"Error processing {website}")
