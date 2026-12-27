import time
from datetime import  timedelta



OPENAI_API_KEY_ONTUSCIA= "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"

MODEL = "gemini-2.5-flash"


PROMPT_ONTUSCIA = "Crea un articolo giornalistico in italiano. Scrivi l'articolo come un giornalista professionista. Non inviare articoli in formato HTML. Non usare elenchi e emojii. Non usare sottotitoli. Non usare il doppio asterisco per il bold"



PROMPT_JAMMA = "Usa il contenuto per creare un articolo giornalistico in italiano. Scrivi l'articolo come un giornalista professionista, nel titolo non mettere le iniziali di ogni parola in maiuscolo, usa solo le maiuscole dove necessario e dove grammaticamente corretto (per esempio nome di paese, persona etc.). Non inviare articoli in formato HTML. Non usare elenchi e emojii. Non usare sottotitoli. Non usare il doppio asterisco per il bold. Pronto per copia incolla."




PROMPT_GIUSTIZIA = "Usa il contenuto di questo documento per creare un articolo giornalistico in italiano. Scrivi l'articolo come un giornalista professionista. Non inviare articoli in formato HTML. Non usare elenchi e emojii. Non usare sottotitoli. Non usare il doppio asterisco per il bold"




TERMINI_RICERCA_GIUSTIZIA = ["BINGO", "Scommesse", "awp", "vlt", "gioco", "azzardo", "lotteria", "lotterie", "intrattenimento", "pvr", "ctd", "preu", "tabaccheria", "sala giochi"]





ogni_quanti_minuti = 1  
massimaDurata = timedelta(hours=8)



ontuscia_sender_email = "jammatv@gmail.com"
ontuscia_sender_password = "ikja mgcj pnxn qmyx"
ontuscia_receiver_email = "maurizio@ontuscia.it"
ontuscia_websites_file = "websitesNovita.txt"  



jamma_sender_email = "jammatv@gmail.com"
jamma_sender_password = "ikja mgcj pnxn qmyx"
jamma_receiver_email = "news@ontuscia.it"
jamma_website_file = "websitesJamma.txt" 



PAROLE_CHIAVE = ["Avvisi", "Novità", "Novita", "News", "AVVISI", "news", "Comunicati", "COMUNICATI", "COMUNICATO", "Pubblicata"]
GOOGLE_API_KEY = "AIzaSyAeIeIakPAHVOHCcliE4szbe2iwO0svGKo"


timeoutGiustizia = 60
timeoutJamma = 60
timeoutOntuscia = 60

