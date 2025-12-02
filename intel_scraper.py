import os
import urllib.robotparser
from urllib.parse import urlparse, urljoin
from click import prompt
from dotenv import load_dotenv
import google.generativeai as genai
import requests
from bs4 import BeautifulSoup
from pydantic import BaseModel

from input_config import COMPETITOR_MASTER_LIST
from input_config import NEWS_ENDPOINTS
from data_models import CompetitorIntel

# Load environment variables
load_dotenv()

# Initialize Gemini client
genai.configure(api_key=os.getenv("GEMINI_API_KEY"))
model = genai.GenerativeModel('gemini-2.5-flash')

min_text_length = 500
max_text_length = 32000
USER_AGENT = os.getenv("SCRAPER_USER_AGENT", "CompetitorIntelBot/1.0")

class PageScrapeResult(BaseModel):

    ok: bool
    text: str
    source_url: str
    reason: str


class NewsArticle(BaseModel):

    headline: str
    url: str


class NewsResult(BaseModel):

    ok: bool
    items: list[NewsArticle]
    source_url: str
    reason: str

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
        resp = requests.get(robots_url, headers={"User-Agent": USER_AGENT}, timeout=10)
        if resp.status_code == 200:
            rp = urllib.robotparser.RobotFileParser()
            rp.parse(resp.text.splitlines())
            return rp.can_fetch(USER_AGENT, url)
    except Exception:
        pass

    return True

def get_base_domain(url):

    '''Extracts base domain from URL.'''

    parsed = urlparse(url)
    return f"{parsed.scheme}://{parsed.netloc}"

def get_a_tags(url):

    '''Scrapes all links from a page, returns list of (anchor_text, url) tuples.'''

    resp = requests.get(url, headers={"User-Agent": USER_AGENT}, timeout=10)
    print(f"    HTTP Status: {resp.status_code}")

    if resp.status_code == 200:
        soup = BeautifulSoup(resp.text, 'html.parser')
        all_anchors = soup.find_all('a', href=True)
        print(f"    Total <a> tags found: {len(all_anchors)}")

        base = get_base_domain(url)
        links = []
        for a in all_anchors:
            href = a.get('href')
            if not href or not isinstance(href, str):
                continue
            anchor_text = a.get_text(strip=True)
            if not anchor_text:
                continue
            if href.startswith('/'):
                links.append((anchor_text, base + href))
            elif href.startswith('http'):
                links.append((anchor_text, href))

        print(f"    Links with anchor text: {len(links)}")
        return links

    print(f"    Failed to fetch page!")
    return []

def filter_links_with_ai(links, competitor_name, service_type):

    '''Uses AI to filter links down to best product pages. Takes list of (anchor_text, url) tuples.'''

    prompt = f"""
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
    # Format as [Anchor Text] URL
    url_lookup = {}
    for anchor_text, url in links:
        prompt += f"\n[{anchor_text}] {url}"
        url_lookup[url] = (anchor_text, url)

    response = model.generate_content(prompt)
    result_text = response.text

    filtered = []
    for line in result_text.split('\n'):
        line = line.strip()
        if line.startswith('http'):
            # Extract just the URL part
            url = line.split()[0] if ' ' in line else line
            if url in url_lookup:
                filtered.append(url_lookup[url])

    return filtered


def filter_articles_with_ai(html_content, competitor_name, news_url):
    '''Uses AI to extract up to 3 news articles (headline + url) from the news HTML.'''

    html_snippet = html_content[:max_text_length]

    prompt = f"""
You are looking at the HTML source of the NEWS/PRESS page for {competitor_name} at {news_url}.

From this HTML, identify up to 3 real news/press/blog articles about {competitor_name}.
For each article, output ONE line in this exact format:

HEADLINE ||| URL

Rules:
    
HTML:
```html
{html_snippet}
"""

    response = model.generate_content(prompt)
    result_text = response.text or ""
    articles: list[NewsArticle] = []

    for line in result_text.splitlines():
        line = line.strip()
        if "|||" not in line:
            continue

        headline, url = line.split("|||", 1)
        headline = headline.strip()
        url = url.strip()
        if not headline or not url:
            continue
        articles.append(NewsArticle(headline=headline, url=url))

        if len(articles) >= 3:
            break

    return articles
                    



def scrape_features(url, competitor_name, service_type):

    '''Scrapes URL, checks robots.txt, returns PageScrapeResult.'''


    if not robot_checker(url):
        return PageScrapeResult(
            ok=False,
            text="",
            source_url=url,
            reason="robots.txt blocked"
        )

    try:
        resp = requests.get(url, headers={"User-Agent": USER_AGENT}, timeout=10)
        if resp.status_code == 200:
            clean_text = clean_html_to_text(resp.text)
            if len(clean_text) < min_text_length:
                return PageScrapeResult(
                    ok=False,
                    text="",
                    source_url=url,
                    reason="insufficient text length"
                )

            return PageScrapeResult(
                ok=True,
                text=clean_text,
                source_url=url,
                reason="success"
            )
        else:
            return PageScrapeResult(
                ok=False,
                text="",
                source_url=url,
                reason=f"HTTP {resp.status_code}"
            )

    except Exception as e:
        return PageScrapeResult(
            ok=False,
            text="",
            source_url=url,
            reason=str(e)
        )

def scrape_all_feature_pages(competitor):

    '''Wrapper that scrapes multiple filtered pages for a competitor.'''


    name = competitor["name"]
    url = competitor["url"]
    service_type = competitor["service_type"]

    # Get all links from homepage
    links = get_a_tags(url)
    print(f"  Found {len(links)} total links from homepage")

    if not links:
        print(f"  WARNING: No links found on homepage!")
        return [], 0

    # Filter to best product pages with AI
    filtered_links = filter_links_with_ai(links, name, service_type)
    print(f"  AI filtered to {len(filtered_links)} links")

    # Scrape each filtered URL and collect successful results
    successful_pages = []
    failed_pages = []
    for _, page_url in filtered_links:
        result = scrape_features(page_url, name, service_type)
        if result.ok:
            successful_pages.append(result)
        else:
            failed_pages.append((page_url, result.reason))

    if failed_pages:
        print(f"  Failed to scrape {len(failed_pages)} pages:")
        for url, reason in failed_pages:
            print(f"    - {url}: {reason}")

    return successful_pages, len(filtered_links)

def get_latest_news(competitor):

    '''Fetches and parses the news page for a competitor.'''

    competitor_name = competitor["name"]

    # Look up news URL
    if competitor_name not in NEWS_ENDPOINTS:
        return NewsResult(
            ok=False,
            items=[],
            source_url="",
            reason="No news endpoint configured"
        )

    news_url = NEWS_ENDPOINTS[competitor_name]

    # Check robots.txt
    if not robot_checker(news_url):
        return NewsResult(
            ok=False,
            items=[],
            source_url=news_url,
            reason="robots.txt blocked"
        )

    # Fetch the news page
    try:
        resp = requests.get(news_url, headers={"User-Agent": USER_AGENT}, timeout=10)
        if resp.status_code != 200:
            return NewsResult(
                ok=False,
                items=[],
                source_url=news_url,
                reason=f"HTTP {resp.status_code}"
            )

        # Extract articles using AI
        articles = filter_articles_with_ai(resp.text, competitor_name, news_url)

        return NewsResult(
            ok=True,
            items=articles,
            source_url=news_url,
            reason="success"
        )

    except Exception as e:
        return NewsResult(
            ok=False,
            items=[],
            source_url=news_url,
            reason=str(e)
        )


def main():

    '''Test function: scrapes all feature pages for competitors.'''

    print("Competitor Intel Scraper - Test")
    print("=" * 40)

    for competitor in COMPETITOR_MASTER_LIST[0:2]:
        print(f"\n{competitor['name']} ({competitor['service_type']})")
        print("-" * 40)

        pages, total = scrape_all_feature_pages(competitor)
        print(f"Successfully scraped {len(pages)}/{total} pages:\n")

        for page in pages:
            print(f"  URL: {page.source_url}")
            print(f"  Text preview: {page.text[:100]}...")
            print()

        # Test news scraping
        print(f"\nFetching latest news for {competitor['name']}...")
        news_result = get_latest_news(competitor)
        if news_result.ok:
            print(f"  ✓ Found {len(news_result.items)} articles:")
            for article in news_result.items:
                print(f"    - {article.headline}")
                print(f"      {article.url}")
        else:
            print(f"  ✗ Failed: {news_result.reason}")
        print()



if __name__ == "__main__":
    main()