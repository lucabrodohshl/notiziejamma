import requests
import datetime
import os
import config
from inviojammaontuscia.services.email_service import connect_smtp, smtp_password
import sys
import time
import smtplib
from email.mime.text import MIMEText
from tqdm import tqdm
script_dir = os.path.dirname(os.path.abspath(__file__))
os.chdir(script_dir)
from requests.packages.urllib3.exceptions import InsecureRequestWarning

# The legacy .bat launchers execute this file directly from the script folder.
sys.path.insert(0, os.path.dirname(script_dir))
from inviojammaontuscia.services.giustizia_client import search_decisions, fetch_decision_text



requests.packages.urllib3.disable_warnings(InsecureRequestWarning)

PROCESSED_IDS_FILE = "ProcedimentiFattiNelTemp.txt" # File to store IDs of processed articles

from google import genai
client = genai.Client(api_key=config.GOOGLE_API_KEY)
# --- End Mock ---

def process_with_ai(file_content, prompt_prefix=config.PROMPT_GIUSTIZIA, model=config.MODEL):
    #print("   -> Sending content to AI for processing...")
    time.sleep(1)
    try:
        response = client.models.generate_content(
            model=model, contents=f"{prompt_prefix} {file_content}"
        )
        #print("   -> AI processing successful.")
        return response.text
    except Exception as e:
        print(f"   -> Error processing with Gemini API: {e}")
        return None


def send_article_via_email(article, website, file_url=""):
    # Replace with your email credentials
    msg = MIMEText(f"Fonte: {file_url}  \n\n" + article)
    msg["Subject"] = f"Jamma da: {file_url}"
    msg["From"] = config.jamma_sender_email
    msg["To"] = config.jamma_receiver_email


    with connect_smtp("smtp.gmail.com", 465) as smtp:
        smtp.login(config.jamma_sender_email.strip(), smtp_password("smtp.gmail.com", config.jamma_sender_password))
        refused = smtp.send_message(msg)
        if refused:
            raise smtplib.SMTPRecipientsRefused(refused)




def fetch_and_clean_article_text(article_url, session):
    return fetch_decision_text(session, article_url, config.timeoutGiustizia)

# --- NEW FUNCTION TO LOAD PROCESSED IDs ---
def load_processed_ids(filename):
    """Loads a set of processed IDs from a file."""
    if not os.path.exists(filename):
        return set() # Return an empty set if the file doesn't exist
    with open(filename, 'r', encoding='utf-8') as f:
        # Using a set for fast O(1) lookups
        return set(line.strip() for line in f)

# --- NEW FUNCTION TO SAVE A PROCESSED ID ---
def save_processed_id(filename, article_id):
    """Appends a new processed ID to the file."""
    with open(filename, 'a', encoding='utf-8') as f:
        f.write(f"{article_id}\n")

def search_giustizia_amministrativa(search_term, year_filter=None, storico=False):
    processed_ids = load_processed_ids(PROCESSED_IDS_FILE)
    try:
        with requests.Session() as session:
            session.headers.update({
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36',
                'Accept-Language': 'it-IT,it;q=0.9',
            })
            decisions = search_decisions(session, search_term, year_filter, config.timeoutGiustizia)
            if not decisions:
                tqdm.write(f"Nessun risultato per '{search_term}'")
                return
            tqdm.write(f"Trovati {len(decisions)} risultati per '{search_term}'")
            with tqdm(decisions, desc=search_term) as progress:
                for decision_id, link in progress:
                    progress.set_description(f"{search_term} - {decision_id}")
                    if decision_id in processed_ids:
                        continue
                    if not storico:
                        article_text = fetch_and_clean_article_text(link, session)
                        if not article_text:
                            continue
                        ai_result = process_with_ai(article_text)
                        if not ai_result:
                            continue
                        try:
                            send_article_via_email(ai_result, "", link)
                        except Exception as exc:
                            tqdm.write(f"Errore invio email per {decision_id}: {exc}")
                            continue
                    save_processed_id(PROCESSED_IDS_FILE, decision_id)
                    processed_ids.add(decision_id)
                    tqdm.write(f"Processato: {decision_id}")
    except Exception as exc:
        tqdm.write(f"Errore ricerca '{search_term}': {exc}")

if __name__ == "__main__":
    
    current_year = str(datetime.date.today().year)
    os.makedirs("Giustizia", exist_ok=True)

    if len(sys.argv) > 1 and sys.argv[1] == "once":
        print("Farò il loop solo una volta")
        for termine_richerca in config.TERMINI_RICERCA_GIUSTIZIA:
            search_giustizia_amministrativa(termine_richerca, current_year)
    elif len(sys.argv) > 1 and sys.argv[1] == "loop":
        print(f"Farò un loop di: {config.massimaDurata} ore e cercherò le notizie ogni {config.ogni_quanti_minuti} minuti")
        start_time = datetime.datetime.now()
        while datetime.datetime.now() - start_time < config.massimaDurata:
            for termine_richerca in config.TERMINI_RICERCA_GIUSTIZIA:
                search_giustizia_amministrativa(termine_richerca, current_year)

            time.sleep(config.ogni_quanti_minuti * 60)
        print("Finito")
    else:
        print("Farò lo storico")
        for termine_richerca in config.TERMINI_RICERCA_GIUSTIZIA:
            search_giustizia_amministrativa(termine_richerca, current_year, storico=True)
	

    