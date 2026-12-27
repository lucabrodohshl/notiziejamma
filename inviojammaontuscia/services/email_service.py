import smtplib
import socket
import ssl
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
import logging
from typing import Optional

from ..config import EmailConfig


logger = logging.getLogger(__name__)


def smtp_password(server: str, password: str) -> str:
    """Accept Gmail app passwords copied in their four groups of characters."""
    if server.lower() == "smtp.gmail.com":
        compact = "".join(password.split())
        if len(compact) == 16:
            return compact
    return password.strip()


def connect_smtp(server: str, port: int):
    """Connect securely with SSL or STARTTLS, including Gmail's alternate port."""
    context = ssl.create_default_context()

    def starttls_connection():
        smtp = smtplib.SMTP(server, 587, timeout=30)
        try:
            smtp.ehlo()
            smtp.starttls(context=context)
            smtp.ehlo()
            return smtp
        except Exception:
            smtp.close()
            raise

    if port == 587:
        return starttls_connection()
    try:
        return smtplib.SMTP_SSL(server, port, context=context, timeout=30)
    except (TimeoutError, ConnectionRefusedError, ConnectionResetError, smtplib.SMTPServerDisconnected):
        if server.lower() == "smtp.gmail.com" and port == 465:
            return starttls_connection()
        raise


def smtp_error_message(error: Exception) -> str:
    if isinstance(error, smtplib.SMTPAuthenticationError):
        return f"Autenticazione SMTP rifiutata ({error.smtp_code}). Usa una password per app Gmail valida."
    if isinstance(error, socket.gaierror):
        return "Impossibile risolvere l'indirizzo DNS del server SMTP."
    if isinstance(error, ssl.SSLCertVerificationError):
        return "Errore di verifica del certificato TLS del server SMTP."
    if isinstance(error, TimeoutError):
        return "Tempo di connessione SMTP scaduto. Verifica la rete e le porte 465/587."
    if isinstance(error, ConnectionRefusedError):
        return "Connessione SMTP rifiutata. Verifica la rete e le porte 465/587."
    if isinstance(error, smtplib.SMTPResponseException):
        return f"Il server SMTP ha restituito l'errore {error.smtp_code}."
    if isinstance(error, smtplib.SMTPException):
        return "Il server SMTP ha interrotto o rifiutato la comunicazione."
    return "Impossibile raggiungere il server SMTP. Verifica la connessione."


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
        return connect_smtp(self.config.smtp_server, self.config.smtp_port)

    def _login(self, smtp):
        smtp.login(self.config.sender_email.strip(), smtp_password(self.config.smtp_server, self.config.sender_password))

    def test_authentication(self) -> tuple[bool, str]:
        """Check the configured SMTP connection and login without sending a message."""
        if not self.config.sender_email or not self.config.sender_password:
            return False, "Inserisci l'indirizzo del mittente e la password per app."
        try:
            with self._connect() as smtp:
                self._login(smtp)
            return True, "Connessione SMTP e autenticazione riuscite."
        except (OSError, smtplib.SMTPException) as error:
            return False, smtp_error_message(error)
        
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
                self._login(smtp)
                refused = smtp.send_message(msg)
                if refused:
                    logger.error("Invio SMTP rifiutato per %d destinatari", len(refused))
                    return False
                
            logger.info(f"Email sent successfully for article from {source_url}")
            return True
            
        except (OSError, smtplib.SMTPException) as e:
            logger.error("%s", smtp_error_message(e))
            return False
        except Exception as e:
            logger.error(f"Unexpected error sending email: {e}")
            return False
