
import json
import os
from copy import deepcopy
from dataclasses import dataclass, field, asdict
from datetime import timedelta
from pathlib import Path
from typing import List, Optional, Dict, Any

from .credentials import get_credential, get_gemini_key, load_credentials, save_credentials


# Base directories
BASE_DIR = Path(__file__).parent.resolve()
DATA_DIR = BASE_DIR / "data"
SETTINGS_FILE = DATA_DIR / "settings.json"
DEFAULT_AI_MODEL = "gemini-3.5-flash-lite"


@dataclass
class AIConfig:
    """Configuration for AI processing."""
    google_api_key: str = field(default_factory=get_gemini_key, repr=False)
    model: str = DEFAULT_AI_MODEL
    retry_max_attempts: int = 5  # Max retry attempts on 503 errors
    retry_min_wait: float = 2.0  # Minimum wait time (seconds) before retry
    retry_max_wait: float = 30.0  # Maximum wait time (seconds) before retry
    retry_multiplier: float = 2.0  # Exponential backoff multiplier
    
    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "AIConfig":
        return cls(**data)


@dataclass
class EmailConfig:
    """Configuration for email sending."""
    smtp_server: str = "smtp.gmail.com"
    smtp_port: int = 465
    sender_email: str = ""
    sender_password: str = field(default="", repr=False)
    receiver_email: str = ""
    subject_prefix: str = ""
    
    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "EmailConfig":
        return cls(**data)


@dataclass
class ScraperConfig:
    """Configuration for a specific scraper."""
    name: str
    email_config: EmailConfig
    websites_file: str
    data_folder: str
    prompt: str
    timeout: int = 60
    keywords: List[str] = field(default_factory=list)
    sites_no_keywords: List[str] = field(default_factory=list)
    search_interval_seconds: int = 0
    
    def to_dict(self) -> Dict[str, Any]:
        data = asdict(self)
        return data
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "ScraperConfig":
        email_data = data.pop("email_config", {})
        email_config = EmailConfig.from_dict(email_data)
        return cls(email_config=email_config, **data)


@dataclass
class GiustiziaConfig:
    """Configuration for the Giustizia Amministrativa scraper."""
    name: str = "giustizia"
    email_config: EmailConfig = field(default_factory=EmailConfig)
    data_folder: str = ""
    prompt: str = ""
    timeout: int = 60
    search_terms: List[str] = field(default_factory=list)
    search_interval_seconds: int = 3
    
    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "GiustiziaConfig":
        email_data = data.pop("email_config", {})
        email_config = EmailConfig.from_dict(email_data)
        return cls(email_config=email_config, **data)


# AI Configuration
AI_CONFIG = AIConfig()

# Jamma Configuration
JAMMA_EMAIL_CONFIG = EmailConfig(
    sender_email="jammatv@gmail.com",
    sender_password=get_credential("jamma_sender_password"),
    receiver_email="news@ontuscia.it",
    subject_prefix="Jamma"
)

JAMMA_PROMPT = """Usa il contenuto per creare un articolo giornalistico in italiano. 
Scrivi l'articolo come un giornalista professionista, nel titolo non mettere le iniziali 
di ogni parola in maiuscolo, usa solo le maiuscole dove necessario e dove grammaticamente 
corretto (per esempio nome di paese, persona etc.). Non inviare articoli in formato HTML. 
Non usare elenchi e emojii. Non usare sottotitoli. Non usare il doppio asterisco per il bold. 
Pronto per copia incolla."""

JAMMA_CONFIG = ScraperConfig(
    name="jamma",
    email_config=JAMMA_EMAIL_CONFIG,
    websites_file=str(DATA_DIR / "websites_jamma.txt"),
    data_folder=str(DATA_DIR / "jamma"),
    prompt=JAMMA_PROMPT,
    timeout=60,
    keywords=[
        "Avvisi", "Novità", "Novita", "News", "AVVISI", "news", 
        "ANNOUNCEMENTS", "INTERACTIVE GAMING", "aktuelnosti", "releases", 
        "Releases", "nieuws", "HEADLINES", "nyheder", "NYHEDER", "Nyheder"
    ],
    sites_no_keywords=[
        "https://www.gamingcommission.be/nl/nieuws/recent-nieuws",
        "https://www.gamingcommission.gov.gr/index.php/enimerosi/deltia-typou",
        "https://www.gluecksspiel-behoerde.de/de/news"
    ]
)

# Ontuscia Configuration
ONTUSCIA_EMAIL_CONFIG = EmailConfig(
    sender_email="jammatv@gmail.com",
    sender_password=get_credential("ontuscia_sender_password"),
    receiver_email="maurizio@ontuscia.it",
    subject_prefix="Ontuscia"
)

ONTUSCIA_PROMPT = """Crea un articolo giornalistico in italiano. 
Scrivi l'articolo come un giornalista professionista. Non inviare articoli in formato HTML. 
Non usare elenchi e emojii. Non usare sottotitoli. Non usare il doppio asterisco per il bold."""

ONTUSCIA_CONFIG = ScraperConfig(
    name="ontuscia",
    email_config=ONTUSCIA_EMAIL_CONFIG,
    websites_file=str(DATA_DIR / "websites_ontuscia.txt"),
    data_folder=str(DATA_DIR / "ontuscia"),
    prompt=ONTUSCIA_PROMPT,
    timeout=60,
    keywords=[
        "Avvisi", "Novità", "Novita", "News", "AVVISI", "news",
        "Comunicati", "COMUNICATI", "COMUNICATO", "Pubblicata"
    ]
)

# Giustizia Amministrativa Configuration
GIUSTIZIA_EMAIL_CONFIG = EmailConfig(
    sender_email="jammatv@gmail.com",
    sender_password=get_credential("giustizia_sender_password"),
    receiver_email="news@ontuscia.it",
    subject_prefix="Giustizia"
)

GIUSTIZIA_PROMPT = """Usa il contenuto di questo documento per creare un articolo giornalistico in italiano. 
Scrivi l'articolo come un giornalista professionista. Non inviare articoli in formato HTML. 
Non usare elenchi e emojii. Non usare sottotitoli. Non usare il doppio asterisco per il bold."""

GIUSTIZIA_SEARCH_TERMS = [
    "BINGO", "Scommesse", "awp", "vlt", "gioco", "azzardo", 
    "lotteria", "lotterie", "intrattenimento", "pvr", "ctd", 
    "preu", "tabaccheria", "sala giochi"
]

GIUSTIZIA_CONFIG = GiustiziaConfig(
    name="giustizia",
    email_config=GIUSTIZIA_EMAIL_CONFIG,
    data_folder=str(DATA_DIR / "giustizia"),
    prompt=GIUSTIZIA_PROMPT,
    timeout=60,
    search_terms=GIUSTIZIA_SEARCH_TERMS
)

# Scheduler Configuration
SCHEDULER_INTERVAL_MINUTES = 1
MAX_DURATION = timedelta(hours=8)

# HTTP Headers
DEFAULT_HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                  "AppleWebKit/537.36 (KHTML, like Gecko) "
                  "Chrome/114.0.0.0 Safari/537.36",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,image/apng,*/*;q=0.8",
    "Accept-Encoding": "gzip, deflate, br",
    "Accept-Language": "en-US,en;q=0.9",
    "Referer": "https://www.google.com/",
    "Connection": "keep-alive",
    "Upgrade-Insecure-Requests": "1",
    "Sec-Fetch-Dest": "document",
    "Sec-Fetch-Mode": "navigate",
    "Sec-Fetch-Site": "cross-site",
    "Sec-Fetch-User": "?1"
}


# Settings file path
SETTINGS_FILE = DATA_DIR / "settings.json"


class ConfigManager:
    """Manages loading and saving configuration to a JSON file."""
    
    _instance: Optional["ConfigManager"] = None
    
    def __init__(self):
        self.settings_file = SETTINGS_FILE
        self._ensure_data_dir()
        self._load_settings()
        
    @classmethod
    def get_instance(cls) -> "ConfigManager":
        """Get the singleton instance."""
        if cls._instance is None:
            cls._instance = ConfigManager()
        return cls._instance
    
    @classmethod
    def reset_instance(cls):
        """Reset the singleton (for reloading settings)."""
        cls._instance = None
        
    def _ensure_data_dir(self):
        """Ensure the data directory exists."""
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        
    def _get_defaults(self) -> Dict[str, Any]:
        """Get default configuration values."""
        return {
            "ai": {
                "google_api_key": "",
                "model": DEFAULT_AI_MODEL,
                "retry_max_attempts": 5,
                "retry_min_wait": 2.0,
                "retry_max_wait": 30.0,
                "retry_multiplier": 2.0
            },
            "jamma": {
                "email": {
                    "smtp_server": "smtp.gmail.com",
                    "smtp_port": 465,
                    "sender_email": "jammatv@gmail.com",
                    "sender_password": "",
                    "receiver_email": "news@ontuscia.it",
                    "subject_prefix": "Jamma"
                },
                "prompt": "Usa il contenuto per creare un articolo giornalistico in italiano. Scrivi l'articolo come un giornalista professionista, nel titolo non mettere le iniziali di ogni parola in maiuscolo, usa solo le maiuscole dove necessario e dove grammaticamente corretto (per esempio nome di paese, persona etc.). Non inviare articoli in formato HTML. Non usare elenchi e emojii. Non usare sottotitoli. Non usare il doppio asterisco per il bold. Pronto per copia incolla.",
                "timeout": 60,
                "search_interval_seconds": 0,
                "keywords": [
                    "Avvisi", "Novità", "Novita", "News", "AVVISI", "news",
                    "ANNOUNCEMENTS", "INTERACTIVE GAMING", "aktuelnosti", "releases",
                    "Releases", "nieuws", "HEADLINES", "nyheder", "NYHEDER", "Nyheder"
                ],
                "sites_no_keywords": [
                    "https://www.gamingcommission.be/nl/nieuws/recent-nieuws",
                    "https://www.gamingcommission.gov.gr/index.php/enimerosi/deltia-typou",
                    "https://www.gluecksspiel-behoerde.de/de/news"
                ]
            },
            "ontuscia": {
                "email": {
                    "smtp_server": "smtp.gmail.com",
                    "smtp_port": 465,
                    "sender_email": "jammatv@gmail.com",
                    "sender_password": "",
                    "receiver_email": "maurizio@ontuscia.it",
                    "subject_prefix": "Ontuscia"
                },
                "prompt": "Crea un articolo giornalistico in italiano. Scrivi l'articolo come un giornalista professionista. Non inviare articoli in formato HTML. Non usare elenchi e emojii. Non usare sottotitoli. Non usare il doppio asterisco per il bold.",
                "timeout": 60,
                "search_interval_seconds": 0,
                "keywords": [
                    "Avvisi", "Novità", "Novita", "News", "AVVISI", "news",
                    "Comunicati", "COMUNICATI", "COMUNICATO", "Pubblicata"
                ]
            },
            "giustizia": {
                "email": {
                    "smtp_server": "smtp.gmail.com",
                    "smtp_port": 465,
                    "sender_email": "jammatv@gmail.com",
                    "sender_password": "",
                    "receiver_email": "news@ontuscia.it",
                    "subject_prefix": "Giustizia"
                },
                "prompt": "Usa il contenuto di questo documento per creare un articolo giornalistico in italiano. Scrivi l'articolo come un giornalista professionista. Non inviare articoli in formato HTML. Non usare elenchi e emojii. Non usare sottotitoli. Non usare il doppio asterisco per il bold.",
                "timeout": 60,
                "search_interval_seconds": 3,
                "search_terms": [
                    "BINGO", "Scommesse", "awp", "vlt", "gioco", "azzardo",
                    "lotteria", "lotterie", "intrattenimento", "pvr", "ctd",
                    "preu", "tabaccheria", "sala giochi"
                ]
            },
            "scheduler": {
                "interval_minutes": 1,
                "max_duration_hours": 8
            }
        }
        
    def _load_settings(self):
        """Load settings from file, using defaults for missing values."""
        defaults = self._get_defaults()
        
        if self.settings_file.exists():
            try:
                with open(self.settings_file, 'r', encoding='utf-8') as f:
                    saved = json.load(f)
                # Merge with defaults (saved values override defaults)
                self.settings = self._deep_merge(defaults, saved)
            except (json.JSONDecodeError, IOError) as e:
                print(f"Warning: Could not load settings file: {e}")
                self.settings = defaults
        else:
            self.settings = defaults

        credentials = load_credentials(self.settings_file.with_name("secrets.json"))
        ai = self.settings["ai"]
        migrate = bool(ai.get("google_api_key"))
        ai["google_api_key"] = (
            credentials.get("gemini_api_key") or ai.get("google_api_key")
            or os.environ.get("GOOGLE_API_KEY") or os.environ.get("GEMINI_API_KEY") or ""
        )
        for source in ("jamma", "ontuscia", "giustizia"):
            email = self.settings[source]["email"]
            migrate = migrate or bool(email.get("sender_password"))
            email["sender_password"] = credentials.get(
                source + "_sender_password", email.get("sender_password", "")
            )
        if migrate or not self.settings_file.exists():
            self.save_settings()

    def _deep_merge(self, base: Dict, override: Dict) -> Dict:
        """Deep merge two dictionaries."""
        result = base.copy()
        for key, value in override.items():
            if key in result and isinstance(result[key], dict) and isinstance(value, dict):
                result[key] = self._deep_merge(result[key], value)
            else:
                result[key] = value
        return result
            
    def save_settings(self):
        """Save current settings to file."""
        self._ensure_data_dir()
        private_path = self.settings_file.with_name("secrets.json")
        credentials = load_credentials(private_path)
        public_settings = deepcopy(self.settings)
        credentials["gemini_api_key"] = public_settings["ai"].pop("google_api_key", "")
        for source in ("jamma", "ontuscia", "giustizia"):
            credentials[source + "_sender_password"] = public_settings[source]["email"].pop("sender_password", "")
        save_credentials(credentials, private_path)
        with open(self.settings_file, 'w', encoding='utf-8') as f:
            json.dump(public_settings, f, indent=2, ensure_ascii=False)
            f.write("\n")

    def save_gemini_key(self, api_key: str) -> None:
        """Save the Gemini credential independently of the other preferences."""
        api_key = api_key.strip()
        if not api_key:
            raise ValueError("Inserisci la chiave API Google.")
        private_path = self.settings_file.with_name("secrets.json")
        credentials = load_credentials(private_path)
        credentials["gemini_api_key"] = api_key
        save_credentials(credentials, private_path)
        self.settings["ai"]["google_api_key"] = api_key
        ConfigManager.reset_instance()
            
    def get(self, *keys, default=None):
        """Get a nested setting value."""
        value = self.settings
        for key in keys:
            if isinstance(value, dict) and key in value:
                value = value[key]
            else:
                return default
        return value
        
    def set(self, *keys_and_value):
        """Set a nested setting value. Last argument is the value."""
        if len(keys_and_value) < 2:
            raise ValueError("Need at least one key and a value")
            
        keys = keys_and_value[:-1]
        value = keys_and_value[-1]
        
        current = self.settings
        for key in keys[:-1]:
            if key not in current:
                current[key] = {}
            current = current[key]
        current[keys[-1]] = value
        
    def get_ai_config(self) -> AIConfig:
        """Get the AI configuration."""
        ai_data = self.get("ai", default={})
        return AIConfig(
            google_api_key=ai_data.get("google_api_key", ""),
            model=ai_data.get("model", DEFAULT_AI_MODEL),
            retry_max_attempts=ai_data.get("retry_max_attempts", 5),
            retry_min_wait=ai_data.get("retry_min_wait", 2.0),
            retry_max_wait=ai_data.get("retry_max_wait", 30.0),
            retry_multiplier=ai_data.get("retry_multiplier", 2.0)
        )
        
    def get_jamma_config(self) -> ScraperConfig:
        """Get the Jamma scraper configuration."""
        jamma = self.get("jamma", default={})
        email_data = jamma.get("email", {})
        
        return ScraperConfig(
            name="jamma",
            email_config=EmailConfig(
                smtp_server=email_data.get("smtp_server", "smtp.gmail.com"),
                smtp_port=email_data.get("smtp_port", 465),
                sender_email=email_data.get("sender_email", ""),
                sender_password=email_data.get("sender_password", ""),
                receiver_email=email_data.get("receiver_email", ""),
                subject_prefix=email_data.get("subject_prefix", "Jamma")
            ),
            websites_file=str(DATA_DIR / "websites_jamma.txt"),
            data_folder=str(DATA_DIR / "jamma"),
            prompt=jamma.get("prompt", ""),
            timeout=jamma.get("timeout", 60),
            search_interval_seconds=jamma.get("search_interval_seconds", 0),
            keywords=jamma.get("keywords", []),
            sites_no_keywords=jamma.get("sites_no_keywords", [])
        )
        
    def get_ontuscia_config(self) -> ScraperConfig:
        """Get the Ontuscia scraper configuration."""
        ontuscia = self.get("ontuscia", default={})
        email_data = ontuscia.get("email", {})
        
        return ScraperConfig(
            name="ontuscia",
            email_config=EmailConfig(
                smtp_server=email_data.get("smtp_server", "smtp.gmail.com"),
                smtp_port=email_data.get("smtp_port", 465),
                sender_email=email_data.get("sender_email", ""),
                sender_password=email_data.get("sender_password", ""),
                receiver_email=email_data.get("receiver_email", ""),
                subject_prefix=email_data.get("subject_prefix", "Ontuscia")
            ),
            websites_file=str(DATA_DIR / "websites_ontuscia.txt"),
            data_folder=str(DATA_DIR / "ontuscia"),
            prompt=ontuscia.get("prompt", ""),
            timeout=ontuscia.get("timeout", 60),
            search_interval_seconds=ontuscia.get("search_interval_seconds", 0),
            keywords=ontuscia.get("keywords", [])
        )
        
    def get_giustizia_config(self) -> GiustiziaConfig:
        """Get the Giustizia Amministrativa scraper configuration."""
        giustizia = self.get("giustizia", default={})
        email_data = giustizia.get("email", {})
        
        return GiustiziaConfig(
            name="giustizia",
            email_config=EmailConfig(
                smtp_server=email_data.get("smtp_server", "smtp.gmail.com"),
                smtp_port=email_data.get("smtp_port", 465),
                sender_email=email_data.get("sender_email", ""),
                sender_password=email_data.get("sender_password", ""),
                receiver_email=email_data.get("receiver_email", ""),
                subject_prefix=email_data.get("subject_prefix", "Giustizia")
            ),
            data_folder=str(DATA_DIR / "giustizia"),
            prompt=giustizia.get("prompt", ""),
            timeout=giustizia.get("timeout", 60),
            search_interval_seconds=giustizia.get("search_interval_seconds", 3),
            search_terms=giustizia.get("search_terms", [])
        )
        
    def get_giustizia_search_terms(self) -> List[str]:
        """Get the list of Giustizia search terms."""
        return self.get("giustizia", "search_terms", default=[])
    
    def set_giustizia_search_terms(self, terms: List[str]):
        """Set the list of Giustizia search terms and save."""
        self.set("giustizia", "search_terms", terms)
        self.save_settings()
        
    def get_scheduler_interval(self) -> int:
        """Get scheduler interval in minutes."""
        return self.get("scheduler", "interval_minutes", default=1)
        
    def get_max_duration(self) -> timedelta:
        """Get maximum duration for loop mode."""
        hours = self.get("scheduler", "max_duration_hours", default=8)
        return timedelta(hours=hours)


def get_config_manager() -> ConfigManager:
    """Get the global configuration manager."""
    return ConfigManager.get_instance()
