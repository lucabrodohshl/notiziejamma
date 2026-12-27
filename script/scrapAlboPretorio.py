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
import config
from inviojammaontuscia.services.email_service import connect_smtp, smtp_password
import PyPDF2
from io import BytesIO   # For in-memory file handling


HUGGINGFACE_API_KEY = config.HUGGINGFACE_API_KEY
GOOGLE_API_KEY = config.GOOGLE_API_KEY
client = genai.Client(api_key=GOOGLE_API_KEY)

PROMPT = "Usa il contenuto del pdf per crearmi un articolo da giornale SEO. Non usare gli asterschi, elenchi e emojii. Non usare sotto titoli. Non usare il doppio asterisco per il bold. Pronto da copia incolla"

def process_with_ai(file_content, prompt_prefix= PROMPT, model="gemini-2.0-flash"):
    """Processes file content with Google's Gemini API."""
    try:
        # No file opening here; content is passed directly.
        response = client.models.generate_content(
            model=model,
            contents=f"{prompt_prefix} {file_content}",
        )
        return response.text

    except Exception as e:  # Catch other errors related to the API call itself
        print(f"Error processing with Gemini API: {e}")
        return None



def process_with_ai_hug(text, prompt_prefix=PROMPT, model_name="mistralai/Devstral-Small-2505"):
    """Processes text with the Hugging Face Inference API."""
    
    # Use environment variable for security
    
    if not HUGGINGFACE_API_KEY:
        return "Error: HUGGINGFACE_API_KEY is not set."

    api_url = "https://api-inference.huggingface.co/models/gpt2"
    headers = {"Authorization": f"Bearer {HUGGINGFACE_API_KEY}"}

    prompt = f"{prompt_prefix} {text}"
    payload = {"inputs": prompt}

    try:
        response = requests.post(api_url, headers=headers, json=payload)
        response.raise_for_status()
        
        json_response = response.json()

        # Handle different model response formats
        if isinstance(json_response, list) and "generated_text" in json_response[0]:
            return json_response[0]["generated_text"]
        elif "generated_text" in json_response:
            return json_response["generated_text"]
        else:
            return f"Unexpected response format: {json_response}"

    except requests.exceptions.RequestException as e:
        print(f"Error calling Hugging Face API: {e}")
        return f"Error: {e}"

    except (KeyError, IndexError, ValueError) as e:
        print(f"Error processing API response: {e}")
        try:
            print(response.json())
        except Exception:
            print("Failed to parse JSON from response.")
        return f"Error: {e}"
# Debug function to save the article to a file
def save_article_to_file(article, website, useless=""):
    filename = f"{website.replace('://', '_').replace('.', '_')}_{datetime.now().strftime('%Y%m%d%H%M%S')}.txt"
    with open(filename, "w", encoding="utf-8") as f:
        f.write(article)

# Function to send the article via email
def send_article_via_email(article, website, file_url=""):
    # Replace with your email credentials
    sender_email = "jammatv@gmail.com"
    sender_password = config.ALBO_SENDER_PASSWORD
    receiver_email = "maurizio@ontuscia.it"

    msg = MIMEText(article)
    msg["Subject"] = f"Fonte: {file_url}"
    msg["From"] = sender_email
    msg["To"] = receiver_email

    with connect_smtp("smtp.gmail.com", 465) as smtp:
        smtp.login(sender_email.strip(), smtp_password("smtp.gmail.com", sender_password))
        refused = smtp.send_message(msg)
        if refused:
            raise smtplib.SMTPRecipientsRefused(refused)


def check_for_new_articles(websites_file, lookback_hours=1):
    """Checks for new articles on a list of websites and processes downloadable files."""

    try:
        with open(websites_file, "r") as f:
            websites = [line.strip() for line in f]
    except FileNotFoundError:
        print(f"Error: Websites file '{websites_file}' not found.")
        return

    print("Starting checking the websites")
    for i,website in enumerate(websites):
        print(website)
        if not os.path.isfile(f"checkpoints/{i+1}.txt"):
            f = open(f"checkpoints/{i+1}.txt", 'w+')# open file in append mode
            f.write('')
            f.close()
        with open(f"checkpoints/{i+1}.txt", 'r+') as file:
            checkpoint_line = file.readline().strip()
        checked_checkpoint=False
        try:
            response = requests.get(website)
            response.raise_for_status()
            soup = BeautifulSoup(response.content, "html.parser")

            for link in soup.find_all("a", href=True):
                article_url = urljoin(website, link["href"])
                if article_url.startswith("http"):
                    try:
                        article_response = requests.get(article_url)
                        article_response.raise_for_status()
                        article_soup = BeautifulSoup(article_response.content, "html.parser")
                        file_link = article_soup.find("a", title="Scarica documento", href=True) 
                        if file_link:
                            numero_pubblicazione=None
                            numero_pubblicazione_strong = article_soup.find("strong", string="Numero pubblicazione") # Find the <strong> tag

                            if numero_pubblicazione_strong:
                                numero_pubblicazione_div = numero_pubblicazione_strong.find_next_sibling("div")
                                if numero_pubblicazione_div:
                                    # Extract the text content of the div:
                                    numero_pubblicazione = numero_pubblicazione_div.get_text(strip=True) #Remove
                                else:
                                    print("Div not found after 'Numero pubblicazione'")
                            else:
                                #with open(f"test.txt", "w+") as file:
                                #    file.write(str(article_soup))
                                print("'Numero Pubblicazione' strong tag not found")
                            if(numero_pubblicazione is None):
                                break
                            
                            if checkpoint_line != numero_pubblicazione and not checked_checkpoint:
                                checked_checkpoint=True
                                with open(f"checkpoints/{i+1}.txt", "w+") as file:
                                    file.write(str(numero_pubblicazione))
                            else:
                                break
                                checked_checkpoint=True
                                continue
                            
                            # Extract the URL from the onclick attribute:
                            print("doing the file")
                            onclick_value = file_link.get("onclick")
                            
                            if onclick_value:
                                #match = re.search(r"'(mc_attachment\.php\?mc=\d+)'", onclick_value) # Regular expression to get URL
                                match = onclick_value.replace("window.open('", "").replace("');", "") 
                                if match:
                                    relative_file_url = match#match.group(1)
                                    file_url = urljoin(article_url, relative_file_url)
                                    process_downloaded_file(file_url, file_link["href"], website)
                                else:
                                    print(match)
                                    filename = f"test_not_succ.txt"
                                    with open(filename, "w", encoding="utf-8") as f:
                                        f.write(str(article_soup))
                                    print("Could not extract file URL from onclick attribute")
                            else:
                                print("No onclick attribute found for 'Scarica documento' link.")
                        else:
                            print("No 'Scarica documento' link found on page.")
                        
                    except requests.exceptions.RequestException as e:
                        print(f"Error fetching article: {article_url} - {e}")

        except requests.exceptions.RequestException as e:
            print(f"Error fetching website: {website} - {e}")



def process_downloaded_file(article_url, file_href, website):
    """Downloads and processes a file (including PDFs) without saving to disk."""
    file_url = urljoin(article_url, file_href)
    try:
        file_response = requests.get(file_url, stream=True)
        file_response.raise_for_status()


        if file_url.lower().endswith(".pdf"):
            try:
                pdf_file = BytesIO(file_response.content)  # Create in-memory file-like object
                pdf_reader = PyPDF2.PdfReader(pdf_file)
                file_content = ""
                for page in pdf_reader.pages:
                    file_content += page.extract_text()

                seo_article = process_with_ai(file_content=file_content)  # Pass the content directly
                if seo_article:
                    save_article_to_file(seo_article, "tests/test", file_url)

            except PyPDF2.errors.PdfReadError as e:  # PDF read error
                print(f"Error reading PDF from URL '{file_url}': {e}")

        else: # Handle other text-based files
            try: # Attempt to decode as text (might need adjustments)
                file_content = file_response.content.decode("utf-8", errors="ignore")
                seo_article = process_with_ai(file_content=file_content)

                if seo_article:
                     send_article_via_email(seo_article, "tests/test",file_url) # Or other output

            except Exception as e: # Catch other decoding or processing issues
                print(f"Error processing text file from URL '{file_url}': {e}")



    except requests.exceptions.RequestException as e:  # HTTP request errors
        print(f"Error downloading file: {file_url} - {e}")

    except requests.exceptions.RequestException as e:
        print(f"Error downloading or processing file: {file_url} - {e}")





if __name__ == "__main__":
    websites_file = "websites.txt"  # Replace with the path to your websites file
    check_for_new_articles(websites_file)