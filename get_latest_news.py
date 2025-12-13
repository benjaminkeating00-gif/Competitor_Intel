from playwright.async_api import async_playwright, Page
import asyncio
import os
import urllib.robotparser
from urllib.parse import urlparse
from dotenv import load_dotenv
import requests

from input_config import (
    KNOWN_ARTICLES, NON_ARTICLE_PATTERNS,
    HTTP_REQUEST_TIMEOUT, PLAYWRIGHT_HEADLESS, PLAYWRIGHT_PAGE_LOAD_TIMEOUT,
    PLAYWRIGHT_WAIT_AFTER_LOAD, PLAYWRIGHT_SCROLL_DELAY, PLAYWRIGHT_FINAL_SCROLL_DELAY,
    PLAYWRIGHT_LAZY_LOAD_DELAY_1, PLAYWRIGHT_LAZY_LOAD_DELAY_2,
    MAX_CANDIDATES_FOR_GEMINI
)

# Load environment variables
load_dotenv()

USER_AGENT: str = os.getenv("SCRAPER_USER_AGENT")  # type: ignore[assignment]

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

async def collect_link_candidates(page: Page, source_url: str, allow_external: bool = False) -> list[dict]:
    """
    Collect all visible links with text and geometry info.

    Args:
        page: Playwright page object (already loaded)
        source_url: The URL of the page being scraped
        allow_external: If False, only include same-domain links. If True, allow external domains.

    Returns:
        List of candidate dicts with keys: url, text, x, y, base_domain
        Sorted by visual position (y, x) from top to bottom, left to right.
        May contain duplicate URLs if they appear multiple times on the page.
    """

    raw_candidates = await page.evaluate('''
        () => {
            const anchors = Array.from(document.querySelectorAll('a[href]'));
            const candidates = [];

            for (const el of anchors) {
                const rect = el.getBoundingClientRect();

                if (rect.width === 0 || rect.height === 0) {
                    continue;
                }

                const href = el.getAttribute('href');
                if (!href) {
                    continue;
                }

                let absoluteUrl;
                try {
                    absoluteUrl = new URL(href, window.location.origin).href;
                } catch (e) {
                    continue;
                }

                if (absoluteUrl.startsWith('mailto:') ||
                    absoluteUrl.startsWith('tel:') ||
                    absoluteUrl.startsWith('javascript:')) {
                    continue;
                }

                let text = (el.innerText || el.textContent || '').replace(/\\s+/g, ' ').trim();

                if (!text) {
                    const img = el.querySelector('img[alt]');
                    if (img && img.alt && img.alt.trim()) {
                        text = img.alt.trim();
                    }
                }

                candidates.push({
                    url: absoluteUrl,
                    text: text,
                    x: rect.left,
                    y: rect.top
                });
            }

            return candidates;
        }
    ''')

    parsed = urlparse(source_url)
    base_domain = f"{parsed.scheme}://{parsed.netloc}"

    filtered = []

    for candidate in raw_candidates:
        url = candidate['url']

        # Filter by domain if needed
        if not allow_external:
            if not url.startswith(base_domain):
                continue

        # Filter out non-article patterns (privacy, terms, etc.)
        path = urlparse(url).path.lower()
        if any(pattern in path for pattern in NON_ARTICLE_PATTERNS):
            continue

        # Skip base listing page itself
        if url.rstrip("/") == source_url.rstrip("/"):
            continue

        candidate['base_domain'] = base_domain
        filtered.append(candidate)

    # Sort by position (top to bottom, left to right)
    filtered.sort(key=lambda x: (x['y'], x['x']))

    return filtered[:MAX_CANDIDATES_FOR_GEMINI]


def validate_known_article(competitor_name: str, candidates: list[dict]) -> bool:
    """
    Sanity check: validates that a known article for this competitor is found in candidates.
    This does NOT filter candidates - it's just for validation.
    """
    if competitor_name not in KNOWN_ARTICLES:
        return True

    expected_url = KNOWN_ARTICLES[competitor_name]
    candidate_urls = [c['url'] for c in candidates]
    return expected_url in candidate_urls


async def process_endpoint(browser, endpoint: dict) -> dict:
  
    """Process a single endpoint and return raw link candidates."""
    result = {
        'name': endpoint['name'],
        'format': endpoint['format'],
        'url': endpoint['url'],
        'candidates': [],
        'error': None,
        'validation_passed': None
    }

    try:
        # Check robots.txt before scraping
        if not robot_checker(endpoint['url']):
            result['error'] = "robots.txt blocked"
            return result 

        page = await browser.new_page()

        await page.set_extra_http_headers({
            'User-Agent': USER_AGENT
        })

        await page.goto(endpoint['url'], wait_until="domcontentloaded", timeout=PLAYWRIGHT_PAGE_LOAD_TIMEOUT)

        # Wait for dynamic content to load
        await asyncio.sleep(PLAYWRIGHT_WAIT_AFTER_LOAD)

        # Simulate mouse movement to bypass bot detection
        await page.mouse.move(100, 100)
        await asyncio.sleep(PLAYWRIGHT_SCROLL_DELAY)
        await page.mouse.move(300, 200)
        await asyncio.sleep(PLAYWRIGHT_SCROLL_DELAY)
        await page.mouse.move(500, 400)
        await asyncio.sleep(PLAYWRIGHT_SCROLL_DELAY)

        # Scroll to trigger lazy-loaded content
        await page.evaluate('window.scrollTo(0, document.body.scrollHeight / 2)')
        await asyncio.sleep(PLAYWRIGHT_LAZY_LOAD_DELAY_1)
        await page.evaluate('window.scrollTo(0, document.body.scrollHeight)')
        await asyncio.sleep(PLAYWRIGHT_LAZY_LOAD_DELAY_2)
        await page.evaluate('window.scrollTo(0, 0)')
        await asyncio.sleep(PLAYWRIGHT_FINAL_SCROLL_DELAY)

        # Collect candidates with appropriate external link handling
        allow_external = (endpoint['format'] == 'external_newsroom')
        candidates = await collect_link_candidates(page, endpoint['url'], allow_external=allow_external)

        # Validate (sanity check only - doesn't filter candidates)
        result['validation_passed'] = validate_known_article(endpoint['name'], candidates)

        result['candidates'] = candidates

        await page.close()
    except Exception as e:
        result['error'] = str(e)

    return result


async def main():
    """
    Main entry point: process all news endpoints and collect link candidates.
    Candidates will be passed to Gemini for intelligent article selection.
    """
    from input_config import NEWS_ENDPOINTS

    print(f"Collecting link candidates from {len(NEWS_ENDPOINTS)} news endpoints...\n")

    async with async_playwright() as p:
        browser = await p.chromium.launch(
            headless=PLAYWRIGHT_HEADLESS,
            args=['--disable-blink-features=AutomationControlled']
        )

        results = []
        for endpoint in NEWS_ENDPOINTS:
            print(f"Processing {endpoint['name']}...")
            result = await process_endpoint(browser, endpoint)
            results.append(result)

            if result['error']:
                print(f"  ERROR: {result['error']}")
            else:
                print(f"  Collected {len(result['candidates'])} candidates")
                validation_status = "✓" if result['validation_passed'] else "✗" if result['validation_passed'] is False else "-"
                print(f"  Validation: {validation_status}")

        await browser.close()

    print(f"\n{'='*80}")
    print("Collection complete. Ready for Gemini processing.")
    print('='*80)

    # Return results for further processing (e.g., passing to Gemini)
    return results


if __name__ == "__main__":
    asyncio.run(main())

