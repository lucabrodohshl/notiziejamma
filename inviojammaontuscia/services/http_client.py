import logging
from typing import Optional, Dict, Any

import requests
from requests.packages.urllib3.exceptions import InsecureRequestWarning

from ..config import DEFAULT_HEADERS


# Disable insecure request warnings
requests.packages.urllib3.disable_warnings(InsecureRequestWarning)

logger = logging.getLogger(__name__)


class HttpClient:
    """Handles HTTP requests with session management and retries."""
    
    def __init__(
        self, 
        headers: Optional[Dict[str, str]] = None,
        timeout: int = 60,
        verify_ssl: bool = False
    ):
        """
        Initialize the HTTP client.
        
        Args:
            headers: Custom headers to use for requests.
            timeout: Request timeout in seconds.
            verify_ssl: Whether to verify SSL certificates.
        """
        self.timeout = timeout
        self.verify_ssl = verify_ssl
        self.session = requests.Session()
        
        # Set up headers
        request_headers = headers or DEFAULT_HEADERS
        self.session.headers.update(request_headers)
        
        # Warm up session
        self._warm_up_session()
        
    def _warm_up_session(self) -> None:
        """Visit a common site to establish cookies."""
        try:
            self.session.get("https://www.google.com", timeout=10)
        except Exception as e:
            logger.debug(f"Session warm-up failed (non-critical): {e}")
            
    def get(self, url: str) -> Optional[requests.Response]:
        """
        Perform a GET request.
        
        Args:
            url: The URL to fetch.
            
        Returns:
            The response object, or None if the request failed.
        """
        try:
            response = self.session.get(
                url,
                timeout=self.timeout,
                verify=self.verify_ssl
            )
            response.raise_for_status()
            return response
            
        except requests.exceptions.Timeout:
            logger.warning(f"Request timeout for {url}")
            return None
        except requests.exceptions.HTTPError as e:
            logger.warning(f"HTTP error for {url}: {e}")
            return None
        except requests.exceptions.RequestException as e:
            logger.error(f"Request failed for {url}: {e}")
            return None
            
    def get_html(self, url: str) -> Optional[str]:
        """
        Fetch and return HTML content from a URL.
        
        Args:
            url: The URL to fetch.
            
        Returns:
            The HTML content as a string, or None if the request failed.
        """
        response = self.get(url)
        if response:
            return response.text
        return None
        
    def get_content(self, url: str) -> Optional[bytes]:
        """
        Fetch and return raw content from a URL.
        
        Args:
            url: The URL to fetch.
            
        Returns:
            The raw content as bytes, or None if the request failed.
        """
        response = self.get(url)
        if response:
            return response.content
        return None
