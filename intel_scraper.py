import os
import urllib.robotparser
from urllib.parse import urlparse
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

min_text_length = 500
max_text_length = 32000
BOT_USER_AGENT = "CompetitorIntelBot/1.0"
BROWSER_USER_AGENT = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"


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


def scrape_features(url, competitor_name, service_type):
    # Check robots.txt first using requests to handle edge cases
    parsed = urlparse(url)
    robots_url = f"{parsed.scheme}://{parsed.netloc}/robots.txt"

    try:
        resp = requests.get(robots_url, headers={"User-Agent": BROWSER_USER_AGENT}, timeout=10)
        if resp.status_code == 200:
            rp = urllib.robotparser.RobotFileParser()
            rp.parse(resp.text.splitlines())
            if not rp.can_fetch(BOT_USER_AGENT, url):
                return {"ok": False, "text": "", "reason": "Blocked by robots.txt for this URL"}
    except Exception:
        pass  # No robots.txt or failed to load, proceed normally

    return {"ok": True, "text": "", "reason": "Allowed by robots.txt"}


def main():
    print("Competitor Intel Scraper - Wiring Test")
    print("=" * 40)

    for competitor in COMPETITOR_MASTER_LIST:
        print(f"Competitor: {competitor['name']}")
        print(f"  URL: {competitor['url']}")
        print(f"  Service Type: {competitor['service_type']}")
        print()

    print(f"Total competitors: {len(COMPETITOR_MASTER_LIST)}")

    for competitor in COMPETITOR_MASTER_LIST:
        result = scrape_features(competitor['url'], competitor['name'], competitor['service_type'])
        print(f"{competitor['name']}: {result}")


if __name__ == "__main__":
    main()
