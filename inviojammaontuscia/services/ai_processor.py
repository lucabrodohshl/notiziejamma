"""
AI content processing service using Google Gemini with retry logic.
"""

import logging
from typing import Optional

from google import genai
from google.api_core import exceptions as google_exceptions
from tenacity import (
    retry,
    stop_after_attempt,
    wait_exponential,
    retry_if_exception_type,
    before_sleep_log,
    RetryError
)

from ..config import AIConfig


logger = logging.getLogger(__name__)


class AIProcessor:
    """Handles AI-powered content processing using Gemini with automatic retry."""
    
    def __init__(self, config: AIConfig):
        """
        Initialize the AI processor.
        
        Args:
            config: AI configuration containing API key, model, and retry settings.
        """
        self.config = config
        if not config.google_api_key:
            raise ValueError("Inserisci la nuova chiave Gemini in Impostazioni > AI > Chiave API Google.")
        self.client = genai.Client(api_key=config.google_api_key)
        
    def _create_retry_decorator(self):
        """
        Create a tenacity retry decorator based on config settings.
        
        Returns:
            A retry decorator configured with exponential backoff.
        """
        return retry(
            retry=retry_if_exception_type((
                google_exceptions.ServiceUnavailable,  # 503 errors
                google_exceptions.ResourceExhausted,   # Rate limit errors
                google_exceptions.DeadlineExceeded,    # Timeout errors
                ConnectionError,                        # Network issues
            )),
            wait=wait_exponential(
                multiplier=self.config.retry_multiplier,
                min=self.config.retry_min_wait,
                max=self.config.retry_max_wait
            ),
            stop=stop_after_attempt(self.config.retry_max_attempts),
            before_sleep=before_sleep_log(logger, logging.WARNING),
            reraise=True
        )
        
    def _generate_content(self, full_prompt: str) -> str:
        """
        Internal method to call the Gemini API.
        
        Args:
            full_prompt: The complete prompt to send.
            
        Returns:
            The generated text content.
            
        Raises:
            Various Google API exceptions that will trigger retry.
        """
        response = self.client.models.generate_content(
            model=self.config.model,
            contents=full_prompt,
        )
        return response.text
        
    def process_content(
        self, 
        content: str, 
        prompt: str
    ) -> Optional[str]:
        """
        Process content using the AI model with automatic retry on failures.
        
        Args:
            content: The raw content to process.
            prompt: The prompt to guide the AI processing.
            
        Returns:
            The processed content, or None if processing failed after all retries.
        """
        full_prompt = f"{prompt}\n\n{content}"
        
        # Create retry-decorated version of the API call
        retry_decorator = self._create_retry_decorator()
        generate_with_retry = retry_decorator(self._generate_content)
        
        try:
            result = generate_with_retry(full_prompt)
            logger.debug(f"Successfully processed content (length: {len(result)})")
            return result
            
        except RetryError as e:
            logger.error(
                f"Failed to process content after {self.config.retry_max_attempts} attempts. "
                f"Last error: {e.last_attempt.exception()}"
            )
            return None
            
        except Exception as e:
            logger.error(f"Unexpected error processing content with Gemini API: {e}")
            return None
            
    def create_article(
        self, 
        html_content: str, 
        prompt: str
    ) -> Optional[str]:
        """
        Create a journalistic article from HTML content.
        
        Args:
            html_content: The raw HTML content to transform.
            prompt: The journalistic style prompt.
            
        Returns:
            A formatted article, or None if processing failed.
        """
        return self.process_content(str(html_content), prompt)
