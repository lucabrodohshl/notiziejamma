import re
from typing import List, Tuple
from urllib.parse import urlparse

from .base_scraper import BaseScraper
from ..config import get_config_manager


class JammaScraper(BaseScraper):
    """
    Scraper for Jamma news sources.
    
    Handles international gambling/gaming news websites with specific
    keyword filtering and Vue component detection.
    """
    
    def __init__(self, stop_check: callable = None):
        """Initialize the Jamma scraper with dynamic configuration."""
        config = get_config_manager().get_jamma_config()
        super().__init__(config, stop_check)
        
    def get_website_name(self, url: str) -> str:
        """
        Get a display name for a website.
        
        Args:
            url: The website URL.
            
        Returns:
            The domain name as the display name.
        """
        parsed = urlparse(url)
        return parsed.netloc or url[:30]
        
    def extract_news_links(
        self, 
        website: str,
        html_content: str,
        diff: str,
        checkpoint: str,
        index: int
    ) -> List[Tuple[str, str]]:
        """
        Extract news links from a Jamma website.
        
        Handles both Vue.js components and traditional HTML with keyword filtering.
        Some sites are configured to skip keyword filtering.
        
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
            
        # Handle sites that don't require keyword filtering
        if website in self.config.sites_no_keywords:
            return self.extract_links_from_diff(diff, website)
            
        # Standard extraction with keyword filtering
        if self.check_keywords_in_diff(diff):
            return self.extract_links_from_diff(diff, website)
            
        return []


def create_jamma_scraper() -> JammaScraper:
    """Factory function to create a Jamma scraper."""
    return JammaScraper()
