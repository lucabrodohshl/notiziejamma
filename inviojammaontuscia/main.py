"""
Main entry point for running the news scrapers.
Supports different run modes: once, loop, or storico (historical).
"""

import argparse
import logging
import sys
import time
from datetime import datetime

from .config import SCHEDULER_INTERVAL_MINUTES, MAX_DURATION
from .scrapers import JammaScraper, OntusciaScraper


# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler('scraper.log')
    ]
)

logger = logging.getLogger(__name__)


def run_once(scraper_type: str) -> None:
    """
    Run the scraper once.
    
    Args:
        scraper_type: 'jamma', 'ontuscia', or 'both'
    """
    scrapers = get_scrapers(scraper_type)
    
    for scraper in scrapers:
        logger.info(f"Running {scraper.config.name} scraper once")
        scraper.run(storico=False)


def run_loop(scraper_type: str) -> None:
    """
    Run the scraper in a continuous loop.
    
    Args:
        scraper_type: 'jamma', 'ontuscia', or 'both'
    """
    scrapers = get_scrapers(scraper_type)
    
    logger.info(
        f"Starting loop: max duration {MAX_DURATION}, "
        f"interval {SCHEDULER_INTERVAL_MINUTES} minutes"
    )
    
    start_time = datetime.now()
    
    while datetime.now() - start_time < MAX_DURATION:
        for scraper in scrapers:
            logger.info(f"Running {scraper.config.name} scraper")
            scraper.run(storico=False)
            
        next_run = datetime.now().strftime("%H:%M:%S")
        wait_seconds = SCHEDULER_INTERVAL_MINUTES * 60
        
        logger.info(
            f"Waiting {SCHEDULER_INTERVAL_MINUTES} minutes "
            f"until next run (current time: {next_run})"
        )
        time.sleep(wait_seconds)
        
    logger.info("Loop completed - maximum duration reached")


def run_storico(scraper_type: str) -> None:
    """
    Run the scraper in historical mode (no emails sent).
    
    Args:
        scraper_type: 'jamma', 'ontuscia', or 'both'
    """
    scrapers = get_scrapers(scraper_type)
    
    for scraper in scrapers:
        logger.info(f"Running {scraper.config.name} scraper in storico mode")
        scraper.run(storico=True)


def get_scrapers(scraper_type: str) -> list:
    """
    Get the appropriate scraper instances.
    
    Args:
        scraper_type: 'jamma', 'ontuscia', or 'both'
        
    Returns:
        List of scraper instances.
    """
    if scraper_type == "jamma":
        return [JammaScraper()]
    elif scraper_type == "ontuscia":
        return [OntusciaScraper()]
    elif scraper_type == "both":
        return [JammaScraper(), OntusciaScraper()]
    else:
        raise ValueError(f"Unknown scraper type: {scraper_type}")


def main():
    """Main entry point with argument parsing."""
    parser = argparse.ArgumentParser(
        description="News scraper for Jamma and Ontuscia sources"
    )
    
    parser.add_argument(
        "mode",
        choices=["once", "loop", "storico"],
        nargs="?",
        default="storico",
        help="Run mode: once (single run), loop (continuous), storico (no emails)"
    )
    
    parser.add_argument(
        "--source",
        choices=["jamma", "ontuscia", "both"],
        default="both",
        help="Which news source to scrape"
    )
    
    parser.add_argument(
        "--debug",
        action="store_true",
        help="Enable debug logging"
    )
    
    args = parser.parse_args()
    
    if args.debug:
        logging.getLogger().setLevel(logging.DEBUG)
        
    logger.info(f"Starting scraper - mode: {args.mode}, source: {args.source}")
    
    try:
        if args.mode == "once":
            run_once(args.source)
        elif args.mode == "loop":
            run_loop(args.source)
        else:
            run_storico(args.source)
    except KeyboardInterrupt:
        logger.info("Scraper interrupted by user")
        sys.exit(0)
    except Exception as e:
        logger.exception(f"Scraper failed with error: {e}")
        sys.exit(1)
        

if __name__ == "__main__":
    main()
