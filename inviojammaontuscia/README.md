# Invio Jamma Ontuscia - News Scraper

A professional, maintainable news scraping system for monitoring websites and sending updates via email.

## Features

- **Modular architecture**: Clean separation between scrapers, services, and configuration
- **Multiple sources**: Support for both Jamma (international gaming news) and Ontuscia (municipal news)
- **AI-powered processing**: Uses Google's Gemini API to transform raw HTML into professional articles
- **Change detection**: Compares HTML to detect new content
- **Vue.js support**: Handles modern Vue.js news components
- **Checkpoint system**: Tracks already-processed articles to avoid duplicates
- **Configurable**: Easy to update settings, keywords, and email recipients

## Project Structure

```
inviojammaontuscia/
├── __init__.py           # Package initialization
├── __main__.py           # Module entry point
├── main.py               # Main runner with CLI
├── config.py             # All configuration settings
├── data/                 # Data storage (auto-created)
│   ├── jamma/
│   │   ├── old_html/
│   │   ├── diff/
│   │   └── checkpoints_novita/
│   ├── ontuscia/
│   │   └── ...
│   ├── websites_jamma.txt
│   └── websites_ontuscia.txt
├── scrapers/
│   ├── __init__.py
│   ├── base_scraper.py   # Abstract base class
│   ├── jamma_scraper.py  # Jamma implementation
│   └── ontuscia_scraper.py
└── services/
    ├── __init__.py
    ├── ai_processor.py   # Gemini AI integration
    ├── email_service.py  # SMTP email sending
    └── http_client.py    # HTTP session management
```

## Installation

1. Install dependencies:
```bash
pip install requests beautifulsoup4 google-generativeai tqdm
```

2. Create your website lists in the `data/` folder:
   - `data/websites_jamma.txt` - One URL per line for Jamma sources
   - `data/websites_ontuscia.txt` - One URL per line for Ontuscia sources

3. Enter the Gemini API key and email credentials in the GUI settings and save.
   Credentials are stored in the local, Git-ignored `data/secrets.json` file.
   The command-line scrapers use the same credentials. Gemini also supports
   the `GOOGLE_API_KEY` or `GEMINI_API_KEY` environment variable.

## Usage

### Giustizia Amministrativa

Il motore di ricerca aggiornato del portale può richiedere JavaScript. Installa
le dipendenze nell'ambiente Python usato dall'applicazione e prepara Chromium
per il fallback automatico di Giustizia Amministrativa:

```bash
python -m pip install -r requirements.txt
python -m playwright install chromium
```

### GUI Application (Recommended)

The easiest way to use this tool is with the graphical interface:

**On macOS:**
- Double-click `run_scraper_gui.command`

**On Windows:**
- Double-click `run_scraper_gui.bat`

The GUI allows you to:
- 📋 View and manage website lists for both Jamma and Ontuscia
- ➕ Add new websites
- ➖ Remove websites
- 💬 Toggle websites on/off (comment/uncomment)
- ▶️ Run scrapers with different modes (once, loop, storico)
- 📊 View real-time log output

### Command Line (Alternative)

You can also run from the command line:

```bash
# Run once (single pass)
python -m inviojammaontuscia once

# Run in continuous loop
python -m inviojammaontuscia loop

# Run in storico mode (no emails sent)
python -m inviojammaontuscia storico
```

### Select source (CLI)
```bash
# Only Jamma sources
python -m inviojammaontuscia once --source jamma

# Only Ontuscia sources
python -m inviojammaontuscia once --source ontuscia

# Both sources (default)
python -m inviojammaontuscia once --source both
```

### Debug mode
```bash
python -m inviojammaontuscia once --debug
```

## Configuration

All settings are centralized in `config.py`:

- **AIConfig**: Gemini API settings
- **EmailConfig**: SMTP server and credentials
- **ScraperConfig**: Per-source configuration including:
  - Website list file
  - Data folder
  - AI prompt
  - Keywords for filtering
  - Request timeout

## Extending

To add a new scraper:

1. Create a new file in `scrapers/` (e.g., `my_scraper.py`)
2. Inherit from `BaseScraper`
3. Implement `get_website_name()` and `extract_news_links()`
4. Add configuration in `config.py`
5. Update `main.py` to include the new source

## Compared to Original

This refactored version offers:

- ✅ **Type hints** for better IDE support
- ✅ **Dataclasses** for configuration
- ✅ **Abstract base class** for shared functionality
- ✅ **Proper logging** instead of print statements
- ✅ **Service separation** (email, AI, HTTP)
- ✅ **Path handling** with pathlib
- ✅ **CLI arguments** instead of positional args
- ✅ **Documentation** and docstrings
- ✅ **Error handling** at all levels
