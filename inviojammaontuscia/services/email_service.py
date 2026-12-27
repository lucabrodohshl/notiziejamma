import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
import logging
from typing import Optional

from ..config import EmailConfig


logger = logging.getLogger(__name__)


class EmailService:
    """Handles sending emails via SMTP."""
    
    def __init__(self, config: EmailConfig):
        """
        Initialize the email service.
        
        Args:
            config: Email configuration containing SMTP settings and credentials.
        """
        self.config = config
        
    def send_article(
        self, 
        article: str, 
        source_url: str = "",
        subject_suffix: str = ""
    ) -> bool:
        """
        Send an article via email.
        
        Args:
            article: The article content to send.
            source_url: The URL where the article was found.
            subject_suffix: Additional text to append to the subject.
            
        Returns:
            True if email was sent successfully, False otherwise.
        """
        try:
            msg = MIMEMultipart()
            
            # Build subject
            subject = f"{self.config.subject_prefix} da: {source_url}"
            if subject_suffix:
                subject = f"{subject} - {subject_suffix}"
            
            msg["Subject"] = subject
            msg["From"] = self.config.sender_email
            msg["To"] = self.config.receiver_email
            
            # Build body
            body = f"Fonte: {source_url}\n\n{article}"
            msg.attach(MIMEText(body, "plain", "utf-8"))
            
            # Send email
            with smtplib.SMTP_SSL(
                self.config.smtp_server, 
                self.config.smtp_port
            ) as smtp:
                smtp.login(
                    self.config.sender_email, 
                    self.config.sender_password
                )
                smtp.send_message(msg)
                
            logger.info(f"Email sent successfully for article from {source_url}")
            return True
            
        except smtplib.SMTPAuthenticationError as e:
            logger.error(f"SMTP authentication failed: {e}")
            return False
        except smtplib.SMTPException as e:
            logger.error(f"SMTP error sending email: {e}")
            return False
        except Exception as e:
            logger.error(f"Unexpected error sending email: {e}")
            return False
