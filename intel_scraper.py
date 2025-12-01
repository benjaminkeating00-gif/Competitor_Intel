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
model = genai.GenerativeModel('gemini-2.5-flash')

min_text_length = 500
max_text_length = 32000
BOT_USER_AGENT = "CompetitorIntelBot/1.0"
BROWSER_USER_AGENT = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"


def clean_html_to_text(html_content):

    '''Strips HTML noise and returns clean text.'''

    soup = BeautifulSoup(html_content, 'html.parser')

    for el in soup.find_all(['script', 'style', 'nav', 'header', 'footer',
                             'aside', 'form', 'noscript', 'iframe', 'svg']):
        el.decompose()
    for el in soup.find_all(class_=['nav', 'navbar', 'menu', 'sidebar', 'footer',
                                     'header', 'cookie', 'popup', 'ads']):
        el.decompose()

    text = ' '.join(soup.get_text(separator=' ', strip=True).split())
    return text[:max_text_length] if len(text) > max_text_length else text

def robot_checker(url):

    '''Checks robots.txt if bot is allowed to scrape.'''

    parsed = urlparse(url)
    robots_url = f"{parsed.scheme}://{parsed.netloc}/robots.txt"

    try:
        resp = requests.get(robots_url, headers={"User-Agent": BROWSER_USER_AGENT}, timeout=10)
        if resp.status_code == 200:
            rp = urllib.robotparser.RobotFileParser()
            rp.parse(resp.text.splitlines())
            return rp.can_fetch(BOT_USER_AGENT, url)
    except Exception:
        pass

    return True

def get_base_domain(url):

    '''Extracts base domain from URL.'''

    parsed = urlparse(url)
    return f"{parsed.scheme}://{parsed.netloc}"

def get_a_tags(url):

    '''Scrapes all links from a page, returns list of URLs.'''

    resp = requests.get(url, headers={"User-Agent": BROWSER_USER_AGENT}, timeout=10)
    if resp.status_code == 200:
        soup = BeautifulSoup(resp.text, 'html.parser')
        base = get_base_domain(url)
        links = []
        for a in soup.find_all('a', href=True):
            href = a.get('href')
            if not href or not isinstance(href, str):
                continue
            if href.startswith('/'):
                links.append(base + href)
            elif href.startswith('http'):
                links.append(href)
        return links
    return []


def filter_links_with_ai(links, competitor_name, service_type):

    '''Uses AI to filter links down to best product pages.'''

    prompt =  prompt = f"""
You are helping me choose which URLs to scrape for competitor "{competitor_name}"
for the service type "{service_type}".

The downstream model will use the scraped content to fill this schema:

- core_capacity: the primary function/capability this competitor offers for this service type.
- key_features: 3–5 concrete, product-level features of that capability.
- source_url: the single best URL to cite for this capability (it will be chosen from the URLs you pick).

From the list of URLs below, choose 8–12 that are the BEST sources to understand
this competitor's actual products and capabilities.

Guidelines:

1. Strongly prefer **specific product, solution, or platform pages** that describe
   one product or capability in some detail (features, benefits, use cases, etc.).
   These often have paths like /product/, /products/, /platform/, /sast/, /sca/,
   /container/, /dast/, /ai-..., /software-supply-chain-..., etc.

2. It is helpful to include:
   - At most ONE or TWO high-level overview pages (e.g. a main platform or AI/AppSec
     overview) *if* they clearly summarize what the company offers.
   - Several deeper, more specific product/solution pages that are clearly related
     to the service type "{service_type}".

3. Avoid selecting:
   - The bare homepage ("/") unless there is no better product or solution page.
   - Generic listing/index pages like a top-level "/solutions", "/resources",
     "/products", or "/platform" index if more specific pages are available.
   - Careers, jobs, pricing-only, login, sign-up, docs/help/support, blog/news,
     press, legal, partner, or generic marketing/resources pages.

Think about which 8–10 URLs you would actually want to read to answer:
"What does {competitor_name} offer for {service_type}, what are its core capabilities,
and what are the 3–5 most important features?"

Return ONLY the chosen URLs, one per line. No bullets, no numbering, no extra text.

List of URLs:
"""
    prompt += "\n".join(links)

    response = model.generate_content(prompt)
    result_text = response.text

    filtered = []
    for line in result_text.split('\n'):
        line = line.strip()
        if line.startswith('http') and line in links:
            filtered.append(line)

    return filtered


def scrape_features(url, competitor_name, service_type):

    '''Scrapes URL, checks robots.txt, returns cleaned text.'''

    if not robot_checker(url):
        print(f"Access to {url} is disallowed by robots.txt.")
        return None

    try:
        resp = requests.get(url, headers={"User-Agent": BROWSER_USER_AGENT}, timeout=10)
        if resp.status_code == 200:
            clean_text = clean_html_to_text(resp.text)
            if len(clean_text) < min_text_length:
                print(f"Insufficient text length from {url}.")
                return None

            
            return (clean_text,url)

    except Exception as e:
        print(f"Error scraping {url}: {e}")

    return None

def main():

    '''Test function: scrapes competitor links.'''

    print("Competitor Intel Scraper - Wiring Test")
    print("=" * 40)

    print(f"Total competitors: {len(COMPETITOR_MASTER_LIST)}")

    for competitor in COMPETITOR_MASTER_LIST[0:3]:
        name = competitor["name"]
        url = competitor["url"]

        print(f"\n{name}")
        print("-" * 30)

        links = get_a_tags(url)
        print(f"  Links found: {len(links)}")


    for competitor in COMPETITOR_MASTER_LIST[0:]:
        print(f"\n\nTesting filter_links_with_ai on {competitor['name']}...")
        links = get_a_tags(competitor["url"])
        filtered = filter_links_with_ai(links, competitor["name"], competitor["service_type"])
        print(f"  Filtered to {len(filtered)} links:")
        for link in filtered:
            print(f"    {link}")

    for competitor in COMPETITOR_MASTER_LIST[0:]:
        print(f"\n\nTesting scrape_features on {competitor['name']}...")
        clean_text = scrape_features(competitor["url"], competitor["name"], competitor["service_type"])
        if clean_text:
            print(f"Success! Text preview:\n{clean_text[0][0:100]}...")
        else:
            print("Failed to scrape.")



if __name__ == "__main__":
    main()