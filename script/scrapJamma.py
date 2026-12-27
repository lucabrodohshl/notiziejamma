
import requests
from bs4 import BeautifulSoup
import re
import smtplib
from email.mime.text import MIMEText
import os
from datetime import datetime, timedelta
from urllib.parse import urljoin
import os
from google import genai
import difflib
import json
import html
import re
from tqdm import tqdm
import time
from google import genai
import config
from inviojammaontuscia.services.email_service import connect_smtp, smtp_password
from inviojammaontuscia.services.pending_mail import PendingMail
client = genai.Client(api_key=config.GOOGLE_API_KEY)
script_dir = os.path.dirname(os.path.abspath(__file__))
os.chdir(script_dir)
from requests.packages.urllib3.exceptions import InsecureRequestWarning

headers = {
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

session = requests.Session()
session.headers.update(headers)
# Optional: Visit the homepage or a referer URL first
session.get("https://www.google.com")  

requests.packages.urllib3.disable_warnings(InsecureRequestWarning)


def extract_news_id(url):
    parts = url.split('/notizie/')
    if len(parts) > 1:
        id_and_slug = parts[1]
        return id_and_slug.split('/')[0]
    return None

def save_article_to_file(article, website, useless=""):
    filename = f"{website.replace('://', '_').replace('.', '_')}_{datetime.now().strftime('%Y%m%d%H%M%S')}.txt"
    with open(filename, "w", encoding="utf-8") as f:
        f.write(article)
def process_with_ai(file_content, prompt_prefix= config.PROMPT_JAMMA, model=config.MODEL):
    """Processes file content with Google's Gemini API."""
    time.sleep(1)
    try:
        # No file opening here; content is passed directly.
        response = client.models.generate_content(
            model=model,
            contents=f"{prompt_prefix} {file_content}",
        )
        return response.text

    except Exception as e:  # Catch other errors related to the API call itself
        tqdm.write(f"Error processing with Gemini API: {e}")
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

PAROLE_CHIAVE = ["Avvisi", "Novità", "Novita", "News", "AVVISI", "news", "ANNOUNCEMENTS", "INTERACTIVE GAMING", "aktuelnosti", "releases", "Releases", "nieuws", "HEADLINES", "nyheder", "NYHEDER", "Nyheder"]
SITI_NO_PAROLE_CHIAVE = ["https://www.gamingcommission.be/nl/nieuws/recent-nieuws", "https://www.gamingcommission.gov.gr/index.php/enimerosi/deltia-typou", "https://www.gluecksspiel-behoerde.de/de/news"]



def get_html_diff(old_html, new_html, old_file_path="old_html.txt", new_file_path="new_html.txt"):
    """
    Compares two HTML strings, saves their splitlines into two files, 
    and returns the list of changed lines in the new HTML.
    """
    # Split into lines
    old_lines = old_html.splitlines()
    new_lines = new_html.splitlines()

    
    # Get diff
    diff = difflib.ndiff(old_lines, new_lines)
    changes = [line[2:] for line in diff if line.startswith('+ ')]	
    
    return "\n".join(changes)



def extract_news_from_vue_component(html_content):
    soup = BeautifulSoup(html_content, "html.parser")
    
    explore_info = soup.find("explore-info")
    if not explore_info:
        tqdm.write("No <explore-info> component found.")
        return []

    contents_raw = explore_info.get(":contents")
    if not contents_raw:
        tqdm.write("No ':contents' attribute found.")
        return []

    # Unescape HTML entities (&quot; -> ", etc.)
    contents_unescaped = html.unescape(contents_raw)

    try:
        contents_json = json.loads(contents_unescaped)
    except json.JSONDecodeError as e:
        tqdm.write("Failed to parse JSON:", e)
        return []

    news_urls = []
    for item in contents_json:
        url = item.get("share_url")
        title = item.get("title")
        if url:
            news_urls.append((title, url))

    return news_urls
def has_vue_news_component(html_content):
    return '<explore-info' in html_content and ':contents="[' in html_content

def check_for_new_articles(websites_file, lookback_hours=1, storico = False):
    """Checks for new articles on a list of websites and processes downloadable files."""
    try:
        with open(websites_file, "r") as f:
            websites = [line.strip() for line in f]
    except FileNotFoundError:
        tqdm.write(f"Error: Websites file '{websites_file}' not found.")
        return

    #print("Starting checking the websites")
    pbar = tqdm(enumerate(websites), total=len(websites))
    for i,website in pbar:
        if(website[0]=='#'):
            tqdm.write(f"Salto {website} perché preceduto da #")
            continue

	
        if not os.path.isfile(f"jamma/checkpoints_novita/{i+1}.txt"):
            f = open(f"jamma/checkpoints_novita/{i+1}.txt", 'w+')# open file in append mode
            f.write('')
            f.close()
        with open(f"jamma/checkpoints_novita/{i+1}.txt", 'r+') as file:
            checkpoint_line = file.readline().strip()
        checked_checkpoint=False
        try:
            
            response = session.get(website, verify=False, timeout=config.timeoutJamma)
            #response = requests.get(website, headers=headers)
            response.raise_for_status()
            #print(response.content)
            new_html = BeautifulSoup(response.content, "html.parser")
            
            filename = f"jamma/old_html/web{i}.txt"
            try:
                with open(filename, "r", encoding="utf-8") as f:
                    old_html =f.read()
            except Exception as e:
                with open(filename, "w", encoding="utf-8") as f:
                    old_html=""
            
            has_vue = has_vue_news_component(str(new_html))
        

            diff = get_html_diff(old_html, str(new_html))

            filename = f"jamma/diff/web{i}.txt"
            with open(filename, "w", encoding="utf-8") as f:
                f.write(str(diff))
            news_links = []
            
            if(has_vue):
                temp = []
                news_links = extract_news_from_vue_component(response.text)
                for title, url in news_links:
                    news_id = extract_news_id(url) or url
                    if news_id != checkpoint_line:
                        temp.append(( news_id, url))
                    else:
                        break
                news_links=temp
                
            else:
                found_links = set()
                  # List to collect the news URLs
                if website in SITI_NO_PAROLE_CHIAVE:
                    diff_html = BeautifulSoup(diff, "html.parser")
                    try:
                        all_links = diff_html.find_all("a", href=True)
                    except Exception as e:
                        tqdm.write("Error extracting links:", e)
                        continue
                    for tag in all_links:
                        href = tag["href"]
                        full_url = urljoin(website, href)
                        if full_url not in found_links:
                            found_links.add(full_url)
                            news_links.append(("NO",full_url)) 
                else:
                    for parola_chiave in PAROLE_CHIAVE:
                        if parola_chiave in diff :
                            diff_html = BeautifulSoup(diff, "html.parser")

                            try:
                                all_links = diff_html.find_all("a", href=True)
                            except Exception as e:
                                tqdm.write("Error extracting links:", e)
                                continue

                            for tag in all_links:
                                href = tag["href"]
                                full_url = urljoin(website, href)

                                if full_url not in found_links:
                                    found_links.add(full_url)
                                    news_links.append(("NO",full_url))  
            tqdm.write(f"Trovate {str(len(news_links))} news per {website}")

            pending = PendingMail("jamma", website)
            with pending.lock:
                pending.load()
                if not storico:
                    pending.add(url for _, url in news_links)
                if has_vue and news_links:
                    with open(f"jamma/checkpoints_novita/{i+1}.txt", "w", encoding="utf-8") as file:
                        file.write(str(news_links[0][0]))
                with open(f"jamma/old_html/web{i}.txt", "w", encoding="utf-8") as file:
                    file.write(str(new_html))
                if storico:
                    continue
                for news_link in tqdm(list(pending.articles), position=1, leave=False):
                    try:
                        seo_article = pending.articles[news_link]
                        if not seo_article:
                            response = requests.get(news_link, headers=headers, timeout=config.timeoutJamma)
                            response.raise_for_status()
                            article_html = BeautifulSoup(response.content, "html.parser")
                            seo_article = process_with_ai(file_content=article_html)
                            if not seo_article:
                                continue
                            pending.remember(news_link, seo_article)
                        send_article_via_email(seo_article, "tests/test", news_link)
                        pending.complete(news_link)
                        tqdm.write(f"Email inviata: {news_link}")
                    except Exception as exc:
                        tqdm.write(f"Email in attesa di invio: {news_link} ({type(exc).__name__})")
        except requests.exceptions.RequestException as e:
            tqdm.write(f"Error fetching website: {website} - {e}")

        

if __name__ == "__main__":
    
    import sys
    if len(sys.argv) > 1 and sys.argv[1] == "once":
        print("Farò il loop solo una volta")
        check_for_new_articles(config.jamma_website_file)
    elif len(sys.argv) > 1 and sys.argv[1] == "loop":
        print(f"Farò un loop di: {config.massimaDurata} ore e cercherò le notizie ogni {config.ogni_quanti_minuti} minuti")
        start_time = datetime.now()
        while datetime.now() - start_time < config.massimaDurata:
            check_for_new_articles(config.jamma_website_file)
            print(f"Aspetto {config.ogni_quanti_minuti} minuti dalle {datetime.datetime.now()}")
            time.sleep(config.ogni_quanti_minuti * 60)
        print("Finito")
    else:
        print("Farò lo storico")
        check_for_new_articles(config.jamma_website_file, storico=True)

