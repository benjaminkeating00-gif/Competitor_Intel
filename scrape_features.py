import os
import urllib.robotparser
from urllib.parse import urlparse
import asyncio
from dotenv import load_dotenv
import google.generativeai as genai
import requests
from bs4 import BeautifulSoup

from input_config import (
    COMPETITOR_MASTER_LIST, GEMINI_MODEL, HTTP_REQUEST_TIMEOUT,
    MIN_PAGE_TEXT_LENGTH, MAX_PAGE_TEXT_LENGTH, TEXT_PREVIEW_LENGTH,
    LINK_FILTER_PROMPT
)
from data_models import PageScrapeResult

# Load environment variables
load_dotenv()

# Initialize Gemini client
genai.configure(api_key=os.getenv("GEMINI_API_KEY"))
model = genai.GenerativeModel(GEMINI_MODEL)

# Legacy variable names (kept for reference)
min_text_length = MIN_PAGE_TEXT_LENGTH
max_text_length = MAX_PAGE_TEXT_LENGTH
USER_AGENT = os.getenv("SCRAPER_USER_AGENT", "CompetitorIntelBot/1.0")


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
        resp = requests.get(robots_url, headers={"User-Agent": USER_AGENT}, timeout=HTTP_REQUEST_TIMEOUT)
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


def get_a_tags(url, competitor_name):
    '''Scrapes all links from a page, returns list of (anchor_text, url) tuples.'''

    resp = requests.get(url, headers={"User-Agent": USER_AGENT}, timeout=HTTP_REQUEST_TIMEOUT)
    print(f"  [{competitor_name}] HTTP Status: {resp.status_code}")

    if resp.status_code == 200:
        soup = BeautifulSoup(resp.text, 'html.parser')
        all_anchors = soup.find_all('a', href=True)
        print(f"  [{competitor_name}] Total <a> tags found: {len(all_anchors)}")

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

        print(f"  [{competitor_name}] Links with anchor text: {len(links)}")
        return links

    print(f"  [{competitor_name}] Failed to fetch page!")
    return []


def filter_links_with_ai(links, competitor_name, service_type):
    '''Uses AI to filter links down to best product pages. Takes list of (anchor_text, url) tuples.'''

    # Format URLs as [Anchor Text] URL
    url_lookup = {}
    url_list_lines = []
    for anchor_text, url in links:
        url_list_lines.append(f"[{anchor_text}] {url}")
        url_lookup[url] = (anchor_text, url)

    url_list = "\n".join(url_list_lines)

    prompt = LINK_FILTER_PROMPT.format(
        competitor_name=competitor_name,
        service_type=service_type,
        url_list=url_list
    )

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
        resp = requests.get(url, headers={"User-Agent": USER_AGENT}, timeout=HTTP_REQUEST_TIMEOUT)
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
    links = get_a_tags(url, name)
    print(f"  [{name}] Found {len(links)} total links from homepage")

    if not links:
        print(f"  [{name}] WARNING: No links found on homepage!")
        return [], 0

    # Filter to best product pages with AI
    filtered_links = filter_links_with_ai(links, name, service_type)
    print(f"  [{name}] AI filtered to {len(filtered_links)} links")

    # Scrape each filtered URL and collect successful results
    successful_pages = []
    failed_pages = []
    for _, page_url in filtered_links:
        result = scrape_features(page_url, name, service_type) #PageScrapeResult
        if result.ok:
            successful_pages.append(result)
        else:
            failed_pages.append((page_url, result.reason))

    if failed_pages:
        print(f"  [{name}] Failed to scrape {len(failed_pages)} pages:")
        for url, reason in failed_pages:
            print(f"    [{name}] - {url}: {reason}")

    return successful_pages, len(filtered_links)


async def process_competitor(competitor):
    """Process a single competitor asynchronously."""
    name = competitor['name']
    print(f"\n{name} ({competitor['service_type']})")
    print("-" * 40)

    # Run the scraping in a thread since it uses synchronous requests/Gemini
    pages, total = await asyncio.to_thread(scrape_all_feature_pages, competitor)

    print(f"[{name}] Successfully scraped {len(pages)}/{total} pages:\n")

    for page in pages:
        print(f"  [{name}] URL: {page.source_url}")
        print(f"  [{name}] Text preview: {page.text[:TEXT_PREVIEW_LENGTH]}...")
        print()

    return {'name': name, 'pages': pages, 'total': total}


async def main():
    '''Scrapes all feature pages for competitors (in parallel).'''

    print("Feature Scraper (Async)")
    print("=" * 40)

    # Process all competitors in parallel
    tasks = [process_competitor(competitor) for competitor in COMPETITOR_MASTER_LIST]
    results = await asyncio.gather(*tasks)

    print("\n" + "=" * 40)
    print("All competitors processed!")
    print("=" * 40)

    return results


if __name__ == "__main__":
    asyncio.run(main())
