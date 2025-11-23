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


def robot_checker(url):
    # Returns True if allowed, False if blocked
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
    parsed = urlparse(url)
    return f"{parsed.scheme}://{parsed.netloc}"

def get_a_tags(url):
    # Returns list of tuples: (href, full_link)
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
                links.append((href, base + href))
            elif href.startswith('http'):
                links.append((href, href))
        return links
    return []


JUNK_PATTERNS = [
    'login', 'signin', 'sign-in', 'signup', 'sign-up', 'register',
    'career', 'jobs', 'job-', '/job/', 'hiring', 'work-with-us',
    'privacy', 'terms', 'legal', 'cookie', 'gdpr', 'compliance',
    'contact', 'support', 'help', 'faq', 'ticket',
    'docs', 'documentation', 'api-reference', 'developer', 'status',
    'partner', 'affiliate', 'reseller',
    'resource', 'whitepaper', 'ebook', 'webinar', 'pdf',
    'blog', 'news', 'press', 'media', 'article', 'post',
    'demo', 'request-demo', 'get-started', 'trial', 'free-trial',
    'pricing', 'plans', 'quote',
    'newsletter', 'subscribe', 'unsubscribe',
    'linkedin', 'twitter', 'facebook', 'youtube', 'instagram', 'github',
    'utm_', 'campaign', 'mailto:', 'tel:', '#',
    'about-us', 'our-team', 'leadership', 'investor', 'company/about'
]

PRODUCT_PATTERNS = [
    'solution', 'platform', 'product', 'why-', 'why_', 'capabilities',
    'overview', 'features', 'how-it-works', 'use-case', 'security',
    'enterprise', 'integrations', 'technology'
]


def filter_product_links(links, base_url):
    base_domain = get_base_domain(base_url)
    seen = set()
    filtered = []

    for href, full_link in links:
        lower = full_link.lower()

        if not full_link.startswith(base_domain):
            continue

        if full_link in seen:
            continue
        seen.add(full_link)

        if any(junk in lower for junk in JUNK_PATTERNS):
            continue

        path = urlparse(full_link).path
        is_product = any(prod in lower for prod in PRODUCT_PATTERNS)
        is_short_path = path.count('/') <= 2 and len(path) < 30

        if is_product or is_short_path:
            filtered.append((href, full_link))

    return filtered


def scrape_features(url, competitor_name, service_type):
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

            
            return clean_text

    except Exception as e:
        print(f"Error scraping {url}: {e}")

    return None

def main():
    print("Competitor Intel Scraper - Wiring Test")
    print("=" * 40)

    print(f"Total competitors: {len(COMPETITOR_MASTER_LIST)}")

    for competitor in COMPETITOR_MASTER_LIST:
        result = robot_checker(competitor['url'])
        print(f"{competitor['name']}: {result}")

    for competitor in COMPETITOR_MASTER_LIST:
        result = scrape_features(competitor['url'], competitor['name'], competitor['service_type'])
        print(f"{competitor['name']}: {len(result) if result else 0} chars")

    len_a_tags = len(get_a_tags("https://www.mend.io/"))
    print(f"Mend.io a-tags found: {len_a_tags}")
    len_filtered = len(filter_product_links(get_a_tags("https://www.mend.io/"), "https://www.mend.io/"))
    print(f"Mend.io filtered product links: {len_filtered}")


if __name__ == "__main__":
    main()