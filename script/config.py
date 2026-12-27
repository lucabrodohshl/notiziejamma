import time
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from inviojammaontuscia.credentials import get_credential, get_gemini_key
from datetime import  timedelta



OPENAI_API_KEY_ONTUSCIA = get_credential("openai_api_key", "OPENAI_API_KEY")

MODEL = "gemini-2.5-flash"


PROMPT_ONTUSCIA = "Crea un articolo giornalistico in italiano. Scrivi l'articolo come un giornalista professionista. Non inviare articoli in formato HTML. Non usare elenchi e emojii. Non usare sottotitoli. Non usare il doppio asterisco per il bold"



PROMPT_JAMMA = "Usa il contenuto per creare un articolo giornalistico in italiano. Scrivi l'articolo come un giornalista professionista, nel titolo non mettere le iniziali di ogni parola in maiuscolo, usa solo le maiuscole dove necessario e dove grammaticamente corretto (per esempio nome di paese, persona etc.). Non inviare articoli in formato HTML. Non usare elenchi e emojii. Non usare sottotitoli. Non usare il doppio asterisco per il bold. Pronto per copia incolla."




PROMPT_GIUSTIZIA = "Usa il contenuto di questo documento per creare un articolo giornalistico in italiano. Scrivi l'articolo come un giornalista professionista. Non inviare articoli in formato HTML. Non usare elenchi e emojii. Non usare sottotitoli. Non usare il doppio asterisco per il bold"




TERMINI_RICERCA_GIUSTIZIA = ["BINGO", "Scommesse", "awp", "vlt", "gioco", "azzardo", "lotteria", "lotterie", "intrattenimento", "pvr", "ctd", "preu", "tabaccheria", "sala giochi"]





ogni_quanti_minuti = 1  
massimaDurata = timedelta(hours=8)



ontuscia_sender_email = "jammatv@gmail.com"
ontuscia_sender_password = get_credential("ontuscia_sender_password")
ontuscia_receiver_email = "maurizio@ontuscia.it"
ontuscia_websites_file = "websitesNovita.txt"  



jamma_sender_email = "jammatv@gmail.com"
jamma_sender_password = get_credential("jamma_sender_password")
jamma_receiver_email = "news@ontuscia.it"
jamma_website_file = "websitesJamma.txt" 



PAROLE_CHIAVE = ["Avvisi", "Novità", "Novita", "News", "AVVISI", "news", "Comunicati", "COMUNICATI", "COMUNICATO", "Pubblicata"]
GOOGLE_API_KEY = get_gemini_key()
HUGGINGFACE_API_KEY = get_credential("huggingface_api_key", "HUGGINGFACE_API_KEY")
ALBO_SENDER_PASSWORD = get_credential("albo_sender_password")


timeoutGiustizia = 60
timeoutJamma = 60
timeoutOntuscia = 60

