import scrapJamma
import scrapNovita
import giustizia
import datetime
import config
import time
import os
script_dir = os.path.dirname(os.path.abspath(__file__))
os.chdir(script_dir)
if __name__ == "__main__":
    import sys
    
    current_year = str(datetime.date.today().year)
    if len(sys.argv) > 1 and sys.argv[1] == "once":
        print("Farò il loop solo una volta")
        scrapJamma.check_for_new_articles(config.jamma_website_file)
        scrapNovita.check_for_new_articles(config.ontuscia_websites_file)
        for termine_richerca in config.TERMINI_RICERCA_GIUSTIZIA:
                giustizia.search_giustizia_amministrativa(termine_richerca, current_year)
    elif len(sys.argv) > 1 and sys.argv[1] == "loop":
        print(f"Farò un loop di: {config.massimaDurata} ore e cercherò le notizie ogni {config.ogni_quanti_minuti} minuti")
        start_time = datetime.datetime.now()
        while datetime.datetime.now() - start_time < config.massimaDurata:
            scrapJamma.check_for_new_articles(config.jamma_website_file)
            scrapNovita.check_for_new_articles(config.ontuscia_websites_file)
            for termine_richerca in config.TERMINI_RICERCA_GIUSTIZIA:
                giustizia.search_giustizia_amministrativa(termine_richerca, current_year)
            print(f"Aspetto {config.ogni_quanti_minuti} minuti dalle {datetime.datetime.now()}")
            time.sleep(config.ogni_quanti_minuti * 60)
        print("Finito")
    else:
        print("Farò lo storico")
        scrapJamma.check_for_new_articles(config.jamma_website_file, storico=True)
        scrapNovita.check_for_new_articles(config.ontuscia_websites_file, storico=True)