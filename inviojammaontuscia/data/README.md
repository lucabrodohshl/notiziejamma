# Data folder for news scraper

This folder is auto-created by the scraper and contains:

- `websites_jamma.txt` - List of Jamma websites to scrape (one per line)
- `websites_ontuscia.txt` - List of Ontuscia websites to scrape (one per line)
- `jamma/` - Data storage for Jamma scraper
- `ontuscia/` - Data storage for Ontuscia scraper

## Website List Format

Each line should contain one URL. Lines starting with `#` are treated as comments and skipped.

Example:
```
https://www.example.com/news
# This site is currently down
# https://www.broken-site.com/news
https://www.another-site.com/articles
```
