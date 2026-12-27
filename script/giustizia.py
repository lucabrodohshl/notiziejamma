import requests
from bs4 import BeautifulSoup
import certifi
import re
import datetime
import os
import config
import sys
import time
import smtplib
from email.mime.text import MIMEText
from tqdm import tqdm
script_dir = os.path.dirname(os.path.abspath(__file__))
os.chdir(script_dir)
from requests.packages.urllib3.exceptions import InsecureRequestWarning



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


    with smtplib.SMTP_SSL("smtp.gmail.com", 465) as smtp:
        smtp.login(config.jamma_sender_email, config.jamma_sender_password)
        smtp.send_message(msg)




def fetch_and_clean_article_text(article_url, session):
    try:
        article_response = session.get(article_url, verify=False)
        article_response.raise_for_status()
        article_soup = BeautifulSoup(article_response.content, 'html.parser')
        return article_soup.get_text(separator=' ', strip=True)
    except requests.exceptions.RequestException as e:
        print(f"      -> Error fetching article content: {e}")
        return None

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

def search_giustizia_amministrativa(search_term, year_filter=None):
    search_page_url = "https://www.giustizia-amministrativa.it/web/guest/dcsnprr"
    session = requests.Session()
    session.headers.update({
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
    })

    # --- LOAD THE SET OF ALREADY PROCESSED IDs ---
    processed_ids = load_processed_ids(PROCESSED_IDS_FILE)
    #print(f"Loaded {len(processed_ids)} previously processed article IDs.")

    #print(f"\nStep 1: Fetching search page...")
    try:
        ca_bundle_path = False
        response = session.get(search_page_url, verify=ca_bundle_path, timeout=config.timeoutGiustizia)
        response.raise_for_status()
        
        soup = BeautifulSoup(response.content, 'html.parser')
        form = soup.find('form', {'name': '_decisioni_pareri_web_DecisioniPareriWebPortlet_INSTANCE_XKc17mrB8J10_fm2'})
        action_url = form.get('action')
        
        payload = {element.get('name'): element.get('value', '') for element in form.find_all(['input', 'select']) if element.get('name')}
        payload['_decisioni_pareri_web_DecisioniPareriWebPortlet_INSTANCE_XKc17mrB8J10_searchtextProvvedimenti'] = search_term
        payload['_decisioni_pareri_web_DecisioniPareriWebPortlet_INSTANCE_XKc17mrB8J10_findBtn'] = 'true'
        payload['_decisioni_pareri_web_DecisioniPareriWebPortlet_INSTANCE_XKc17mrB8J10_numeroProvvedimenti'] = ''
        if year_filter:
            payload['_decisioni_pareri_web_DecisioniPareriWebPortlet_INSTANCE_XKc17mrB8J10_DataYearItem'] = year_filter
        page_size_name = '_decisioni_pareri_web_DecisioniPareriWebPortlet_INSTANCE_XKc17mrB8J10_pageSize'
        payload[page_size_name] = '60' # Request 60 results per page, the maximum allowed
        #print(f"Requesting {payload[page_size_name]} results per page.")
        #print(f"Step 2: Submitting search for '{search_term}' (Year: {year_filter or 'Any'})...")
        search_response = session.post(action_url, data=payload, headers={'Referer': search_page_url}, verify=ca_bundle_path)
        search_response.raise_for_status()

        results_soup = BeautifulSoup(search_response.content, 'html.parser')
        result_articles = results_soup.find_all('article', class_='ricerca--item')
        
        if not result_articles:
            #print(f"\nNo new results found for '{search_term}' with the year filter '{year_filter}'.")
            return
        
        #print(f"\n--- Found {len(result_articles)} results. Checking against processed list... ---\n")
        print(f"\n--- Trovati {len(result_articles)} articoli. Procedo a controllare se sono già fatti... ---\n")
        pbar = tqdm(enumerate(result_articles, 1), total=len(result_articles))
        for i, article in pbar:
            title_tag = article.find('a', class_='visualizza-provvedimento-h')
            
            # --- EXTRACT THE UNIQUE DECISION NUMBER ---
            # The title text contains the number we need: "202505176 (CONSIGLIO DI STATO...)"
            provvedimento_id = "N/A"
            if title_tag:
                title_text = title_tag.text.strip()
                id_match = re.match(r"(\d+)", title_text)
                if id_match:
                    provvedimento_id = id_match.group(1)
            
            #print(f"Processing Result #{i}: ID = {provvedimento_id}")
            pbar.set_description(f"{search_term} - {provvedimento_id}")
            # --- CHECK IF ALREADY PROCESSED ---
            if provvedimento_id in processed_ids:
                tqdm.write(f" {provvedimento_id} già fatto, lo salto.\n")
                continue # Skip to the next article in the loop

            # --- If not skipped, proceed with processing ---
            link = "N/A"
            if title_tag and title_tag.has_attr('onclick'):
                match = re.search(r'"(https?://[^"]*)"', title_tag['onclick'])
                if match:
                    link = match.group(1)
            
            #print(f"  -> Found Link: {link}")

            if link != "N/A" and provvedimento_id != "N/A":
                article_text = fetch_and_clean_article_text(link, session)
                if article_text:
                    ai_result = process_with_ai(article_text)
                    if ai_result:
                        #file_name = f"Giustizia/{search_term}_{provvedimento_id}.txt"
                        #with open(file_name, "w", encoding="utf-8") as file:
                        #    file.write(ai_result)
                        #print(f"   -> Successfully saved AI-generated article to '{file_name}'")
                    	try:
                    		send_article_via_email(ai_result,"", link)
                    	except Exception as e:
                    		tqdm.write("Errore nel mandare email", e) 
                        
                        # --- SAVE THE ID TO THE PROCESSED FILE ---
                    	save_processed_id(PROCESSED_IDS_FILE, provvedimento_id)
                        #print(f"   -> Marked ID {provvedimento_id} as processed.\n")

    except Exception as e:
        tqdm.write(f"An unexpected error occurred: {e}")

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
        search_giustizia_amministrativa(config.TERMINI_RICERCA_GIUSTIZIA, str(datetime.date.today().year))
	

    