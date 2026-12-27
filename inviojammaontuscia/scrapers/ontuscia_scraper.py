import re
from typing import List, Tuple
from urllib.parse import urlparse

from .base_scraper import BaseScraper
from ..config import get_config_manager


class OntusciaScraper(BaseScraper):
    """
    Scraper for Ontuscia/municipal news sources.
    
    Handles Italian municipal websites with Vue component detection
    and name extraction from URL patterns.
    """
    
    def __init__(self, stop_check: callable = None):
        """Initialize the Ontuscia scraper with dynamic configuration."""
        config = get_config_manager().get_ontuscia_config()
        super().__init__(config, stop_check)
        
    def get_website_name(self, url: str) -> str:
        """
        Get a display name for a website (municipality name).
        
        Extracts municipality name from common URL patterns like:
        - comune.nomecitta.it
        - www.nomecitta.it
        - Special handling for halleyweb.com
        
        Args:
            url: The website URL.
            
        Returns:
            The municipality name or URL segment.
        """
        parsed = urlparse(url)
        
        # Special case for halleyweb
        if "halleyweb.com" in parsed.netloc:
            return "Villa San Giovanni in Tuscia"
            
        # Extract name from common patterns
        match = re.search(r"(?:www\.)?(?:comune\.)?([a-z]+)", parsed.netloc)
        if match:
            return match.group(1).capitalize()
            
        return "NA"
        
    def extract_news_links(
        self, 
        website: str,
        html_content: str,
        diff: str,
        checkpoint: str,
        index: int
    ) -> List[Tuple[str, str]]:
        """
        Extract news links from an Ontuscia website.
        
        Handles Vue.js components and falls back to link extraction from diffs.
        No keyword filtering is applied for Ontuscia sources.
        
        Args:
            website: The website URL.
            html_content: The current HTML content.
            diff: The diff from the previous version.
            checkpoint: The current checkpoint value.
            index: The website index.
            
        Returns:
            List of (news_id, url) tuples for new articles.
        """
        news_links: List[Tuple[str, str]] = []
        
        # Check for Vue.js news component
        if self.has_vue_news_component(html_content):
            vue_links = self.extract_news_from_vue_component(html_content)
            
            for title, url in vue_links:
                news_id = self.extract_news_id(url)
                if news_id != checkpoint:
                    news_links.append((news_id or "NO", url))
                else:
                    break
                    
            # Update checkpoint with first (newest) item
            if news_links:
                self.save_checkpoint(index, news_links[0][0])
                
            return news_links
            
        # Standard extraction (no keyword filtering for Ontuscia)
        return self.extract_links_from_diff(diff, website)


def create_ontuscia_scraper() -> OntusciaScraper:
    """Factory function to create an Ontuscia scraper."""
    return OntusciaScraper()
