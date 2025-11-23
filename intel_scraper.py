import os
from dotenv import load_dotenv
import google.generativeai as genai
import requests
from bs4 import BeautifulSoup

from input_config import COMPETITOR_MASTER_LIST
from data_models import CompetitorIntel

# Load environment variables
load_dotenv()

# Initialize Gemini client
genai.configure(api_key=os.getenv("GEMINI_API_KEY"))

min_text_length = 500  # Minimum text length for processing
max_text_length = 32000  # Maximum text length for processing
User_Agent = "CompetitorIntelBot/1.0"

def main():
    # Main function to loop through competitors and verify wiring.
    print("Competitor Intel Scraper - Wiring Test")
    print("=" * 40)

    for competitor in COMPETITOR_MASTER_LIST:
        print(f"Competitor: {competitor['name']}")
        print(f"  URL: {competitor['url']}")
        print(f"  Service Type: {competitor['service_type']}")
        print()

    print(f"Total competitors: {len(COMPETITOR_MASTER_LIST)}")


if __name__ == "__main__":
    main()

def clean_html_to_text(html_content):
    # Remove noise elements and extract clean text for Gemini
    soup = BeautifulSoup(html_content, 'html.parser')

    for el in soup.find_all(['script', 'style', 'nav', 'header', 'footer',
                             'aside', 'form', 'noscript', 'iframe', 'svg']):
        el.decompose()
    for el in soup.find_all(class_=['nav', 'navbar', 'menu', 'sidebar', 'footer',
                                     'header', 'cookie', 'popup', 'ads']):
        el.decompose()

    text = ' '.join(soup.get_text(separator=' ', strip=True).split())
    return text[:max_text_length] if len(text) > max_text_length else text





def scrape_features(url, competitor_name, service_type)
    