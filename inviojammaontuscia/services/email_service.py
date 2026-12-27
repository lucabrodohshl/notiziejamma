import smtplib
import ssl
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

    def _connect(self):
        return smtplib.SMTP_SSL(
            self.config.smtp_server, self.config.smtp_port,
            context=ssl.create_default_context(), timeout=30
        )

    def test_authentication(self) -> tuple[bool, str]:
        """Check the configured SMTP connection and login without sending a message."""
        if not self.config.sender_email or not self.config.sender_password:
            return False, "Inserisci l'indirizzo del mittente e la password per app."
        try:
            with self._connect() as smtp:
                smtp.login(self.config.sender_email, self.config.sender_password)
            return True, "Connessione SMTP e autenticazione riuscite."
        except smtplib.SMTPAuthenticationError as error:
            return False, f"Autenticazione SMTP rifiutata ({error.smtp_code}). Verifica la password per app Gmail."
        except OSError:
            return False, "Impossibile raggiungere il server SMTP. Verifica la connessione."
        except smtplib.SMTPException:
            return False, "Il server SMTP ha rifiutato la connessione. Verifica le impostazioni del mittente."
        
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
            with self._connect() as smtp:
                smtp.login(
                    self.config.sender_email, 
                    self.config.sender_password
                )
                refused = smtp.send_message(msg)
                if refused:
                    logger.error("Invio SMTP rifiutato per %d destinatari", len(refused))
                    return False
                
            logger.info(f"Email sent successfully for article from {source_url}")
            return True
            
        except smtplib.SMTPAuthenticationError as e:
            logger.error("Autenticazione SMTP rifiutata (%s). Verifica la password per app Gmail.", e.smtp_code)
            return False
        except smtplib.SMTPException as e:
            logger.error(f"SMTP error sending email: {e}")
            return False
        except Exception as e:
            logger.error(f"Unexpected error sending email: {e}")
            return False
