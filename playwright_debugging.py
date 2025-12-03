from playwright.async_api import async_playwright, Page
import asyncio
from urllib.parse import urlparse

from input_config import KNOWN_ARTICLES, ARTICLE_PATTERNS, NON_ARTICLE_PATTERNS

# Set to True to print all link candidates with positions and text (useful for debugging filtering issues)
DEBUG_NEWS_CANDIDATES = True


async def collect_link_candidates(page: Page, source_url: str, allow_external: bool = False) -> list[dict]:
    """Collect all visible links with text and geometry info (dumb collector)."""

    # Collect raw candidates in JavaScript
    raw_candidates = await page.evaluate('''
        () => {
            const anchors = Array.from(document.querySelectorAll('a[href]'));
            const candidates = [];

            for (const el of anchors) {
                const rect = el.getBoundingClientRect();

                // Skip invisible elements
                if (rect.width === 0 || rect.height === 0) {
                    continue;
                }

                const href = el.getAttribute('href');
                if (!href) {
                    continue;
                }

                // Resolve to absolute URL
                let absoluteUrl;
                try {
                    absoluteUrl = new URL(href, window.location.origin).href;
                } catch (e) {
                    continue;
                }

                // Skip non-http schemes
                if (absoluteUrl.startsWith('mailto:') ||
                    absoluteUrl.startsWith('tel:') ||
                    absoluteUrl.startsWith('javascript:')) {
                    continue;
                }

                // Get visible text (never fall back to innerHTML)
                let text = (el.innerText || el.textContent || '').replace(/\\s+/g, ' ').trim();

                // If no text, try to get img alt attribute
                if (!text) {
                    const img = el.querySelector('img[alt]');
                    if (img && img.alt && img.alt.trim()) {
                        text = img.alt.trim();
                    }
                }

                // Keep candidate even if text is empty (set to empty string, never innerHTML)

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

    # Filter in Python
    parsed = urlparse(source_url)
    base_domain = f"{parsed.scheme}://{parsed.netloc}"

    filtered = []

    for candidate in raw_candidates:
        url = candidate['url']

        # For external newsrooms, keep all links. For blogs, same-domain only
        if not allow_external:
            if not url.startswith(base_domain):
                continue

        # Skip non-content patterns
        path = urlparse(url).path.lower()
        if any(pattern in path for pattern in NON_ARTICLE_PATTERNS):
            continue

        # Keep all variants (no deduplication yet - let heuristics choose best text)
        candidate['base_domain'] = base_domain
        filtered.append(candidate)

    # Sort by position (top to bottom, left to right)
    filtered.sort(key=lambda x: (x['y'], x['x']))

    # Return more candidates to account for duplicates
    return filtered[:50]


def pick_articles_with_heuristics(candidates: list[dict], max_articles: int) -> list[str]:
    """
    Apply lighter heuristics to pick top N articles from sorted candidates.
    Assumes candidates are already sorted (y, x), same-domain, and filtered by NON_ARTICLE_PATTERNS.
    May contain duplicate URLs with different text variants - will pick best variant after nav filtering.
    """

    # Nav-like phrases to skip (lowercase)
    NAV_PHRASES = [
        'home', 'book a demo', 'contact', 'careers', 'cookie policy',
        'resources', 'platform', 'solutions', 'products', 'blog',
        'about', 'about us', 'services', 'pricing', 'login', 'sign up',
        'signup', 'get started', 'try free', 'privacy policy', 'terms',
        'support', 'documentation', 'docs', 'help', 'partners',
        'company', 'customers', 'team', 'investors', 'press kit',
        'media kit', 'brand', 'join us', 'subscribe', 'newsroom'
    ]

    # Step 1: Filter out navigation items (but keep all non-nav variants for each URL)
    non_nav_candidates = []

    for candidate in candidates:
        text = candidate['text'].strip()
        text_lower = text.lower()

        # Check if text is obviously navigation
        is_nav = False

        # Skip if no text at all
        if not text:
            is_nav = True
        # Exact match against nav phrases
        elif text_lower in NAV_PHRASES:
            is_nav = True
        else:
            # Check for longer nav phrases contained in text
            for phrase in NAV_PHRASES:
                if len(phrase) > 8 and phrase in text_lower:
                    is_nav = True
                    break

        # Check if very short and generic (single word < 12 chars)
        if not is_nav and len(text) < 12 and ' ' not in text.strip():
            is_nav = True

        # Keep non-nav candidates
        if not is_nav:
            non_nav_candidates.append(candidate)

    # Step 2: Deduplicate by URL, keeping first non-nav variant
    # (candidates are already sorted by position, so first = topmost)
    seen_urls = set()
    unique_candidates = []

    for candidate in non_nav_candidates:
        url = candidate['url']
        if url not in seen_urls:
            seen_urls.add(url)
            unique_candidates.append(candidate)

    # Step 3: Separate into article_like and fallback based on path patterns
    article_like = []
    fallback = []

    for candidate in unique_candidates:
        path = urlparse(candidate['url']).path.lower()
        has_article_pattern = any(pattern in path for pattern in ARTICLE_PATTERNS)

        if has_article_pattern:
            article_like.append(candidate)
        else:
            fallback.append(candidate)

    # Step 4: Build final list: prefer article_like, then fallback
    selected = []

    # Take from article_like first
    for candidate in article_like:
        if len(selected) >= max_articles:
            break
        selected.append(candidate['url'])

    # Fill remaining slots from fallback if needed
    for candidate in fallback:
        if len(selected) >= max_articles:
            break
        selected.append(candidate['url'])

    return selected


async def extract_top_articles(page: Page, source_url: str, max_articles: int = 3, allow_external: bool = False) -> list[str]:
    """
    Extracts the first N article links from a blog/news page based on visual position.

    Args:
        page: Playwright page object (already loaded)
        source_url: The URL of the blog/news page (for filtering same-domain links)
        max_articles: Number of top articles to extract (default 3)
        allow_external: Whether to allow external domain links (for external newsrooms)

    Returns:
        List of article URLs, sorted by vertical position on page
    """
    candidates = await collect_link_candidates(page, source_url, allow_external=allow_external)
    return pick_articles_with_heuristics(candidates, max_articles)


def validate_known_article(competitor_name: str, candidates: list[dict]) -> bool:
    """
    Validates that a known article for this competitor is found in candidates.
    This is a regression test to ensure we're not missing important articles.

    Args:
        competitor_name: Name of the competitor (e.g., "HiddenLayer")
        candidates: List of candidate dicts with 'url' keys

    Returns:
        True if known article found, False otherwise
    """
    if competitor_name not in KNOWN_ARTICLES:
        # No validation article defined for this competitor
        return True

    expected_url = KNOWN_ARTICLES[competitor_name]
    candidate_urls = [c['url'] for c in candidates]

    found = expected_url in candidate_urls

    if found:
        print(f"     VALIDATION PASSED: Found known article", flush=True)
    else:
        print(f"     VALIDATION FAILED: Known article NOT found in candidates", flush=True)
        print(f"        Expected: {expected_url}", flush=True)
        print(f"        Please check if article is being filtered incorrectly", flush=True)

    return found


async def process_endpoint(browser, endpoint: dict) -> dict:
    """Process a single endpoint and return results."""
    result = {
        'name': endpoint['name'],
        'format': endpoint['format'],
        'url': endpoint['url'],
        'articles': [],
        'error': None
    }

    try:
        # Create page with stealth settings
        page = await browser.new_page()

        # Set a real user agent
        await page.set_extra_http_headers({
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'
        })

        # Listen for console errors (for Lakera only)
        if endpoint['name'] == 'Lakera':
            page.on('console', lambda msg: print(f"     [BROWSER CONSOLE] {msg.type}: {msg.text}", flush=True))

        # DEBUG: Print what we're trying to load
        print(f"\n  DEBUG [{endpoint['name']}]:", flush=True)
        print(f"     Config URL: {endpoint['url']}", flush=True)

        # Use domcontentloaded instead of networkidle (networkidle times out on many sites)
        await page.goto(endpoint['url'], wait_until="domcontentloaded", timeout=60000)

        # DEBUG: Verify what actually loaded (check for redirects)
        actual_url = page.url
        location_href = await page.evaluate('window.location.href')
        print(f"     Playwright page.url: {actual_url}", flush=True)
        print(f"     JavaScript location.href: {location_href}", flush=True)

        if actual_url != endpoint['url']:
            print(f"     REDIRECT DETECTED! Expected {endpoint['url']} but got {actual_url}", flush=True)

        # Wait for async rendering (all sites need this for JavaScript to load)
        # 7 seconds is needed for React/Vue/Angular apps to fully hydrate and render content
        print(f"     Waiting for dynamic content to load...", flush=True)
        await asyncio.sleep(7)

        # Simulate mouse movement for all sites to help bypass bot detection
        print(f"     Simulating mouse movement...", flush=True)
        await page.mouse.move(100, 100)
        await asyncio.sleep(0.2)
        await page.mouse.move(300, 200)
        await asyncio.sleep(0.2)
        await page.mouse.move(500, 400)
        await asyncio.sleep(0.2)

        if endpoint['name'] == 'Lakera':
            load_more = await page.evaluate('''
                Array.from(document.querySelectorAll('button, a, div'))
                    .filter(el => {
                        const text = el.textContent.toLowerCase();
                        return text.includes('load') || text.includes('more');
                    })
                    .map(el => ({tag: el.tagName, text: el.textContent.trim().substring(0, 50)}))
            ''')

            if load_more:
                print(f"     Found {len(load_more)} potential load triggers:", flush=True)
                for btn in load_more[:3]:
                    print(f"       - {btn['tag']}: {btn['text']}", flush=True)

            await page.screenshot(path='lakera_debug.png')
            print(f"     Screenshot saved to: lakera_debug.png", flush=True)

            all_articles = await page.evaluate('''
                Array.from(document.querySelectorAll('a[href*="/news/"], a[href*="/blog/"]'))
                    .map(a => a.href)
                    .filter(href =>
                        (href.includes('/news/') || href.includes('/blog/')) &&
                        !href.endsWith('/news/') &&
                        !href.endsWith('/blog/')
                    )
            ''')

            unique_articles = list(set(all_articles))
            print(f"     Total unique news/blog article links: {len(unique_articles)}", flush=True)
            print(f"     Article URLs found:", flush=True)
            for i, url in enumerate(sorted(unique_articles)[:20], 1):
                print(f"       {i}. {url}", flush=True)

            black_hat_url = "https://www.lakera.ai/news/lakera-black-hat-2025"
            if black_hat_url in unique_articles:
                print(f"     Black Hat 2025 article FOUND", flush=True)
            else:
                print(f"     Black Hat 2025 article NOT FOUND", flush=True)
                print(f"        Expected: {black_hat_url}", flush=True)

        # Scroll to trigger lazy-loaded content and ensure all links are in the DOM
        # Some sites only load content when scrolling near it (intersection observers)
        await page.evaluate('window.scrollTo(0, document.body.scrollHeight / 2)')
        await asyncio.sleep(0.5)
        await page.evaluate('window.scrollTo(0, document.body.scrollHeight)')
        await asyncio.sleep(0.5)
        await page.evaluate('window.scrollTo(0, 0)')
        await asyncio.sleep(0.3)

        # Determine if we should allow external links (for newsrooms linking to press coverage)
        allow_external = (endpoint['format'] == 'external_newsroom')
        candidates = await collect_link_candidates(page, endpoint['url'], allow_external=allow_external)

        # Run validation to ensure we're finding known articles (regression test)
        validate_known_article(endpoint['name'], candidates)

        # Debug output: print all candidates with their positions and text
        # This helps diagnose when the wrong articles are being selected
        if DEBUG_NEWS_CANDIDATES:
            print(f"\n  DEBUG: {endpoint['name']} - Found {len(candidates)} candidates:")
            for i, candidate in enumerate(candidates):
                y = int(candidate['y'])
                url = candidate['url']
                text = candidate['text'][:80] if candidate['text'] else '[no visible text]'
                print(f"    {i}: y={y} | {url} | {text}")

        # Apply heuristics to pick the top N articles from candidates
        articles = pick_articles_with_heuristics(candidates, max_articles=3)
        result['articles'] = articles

        await page.close()
    except Exception as e:
        result['error'] = str(e)

    return result


async def main():
    from input_config import NEWS_ENDPOINTS

    print(f"Processing {len(NEWS_ENDPOINTS)} news endpoints with validation...\n", flush=True)

    async with async_playwright() as p:
        # Launch browser with anti-detection settings
        # headless=False: Some sites (like HiddenLayer) detect headless mode and serve different content
        # AutomationControlled: Removes the "navigator.webdriver" flag that sites check for bots
        browser = await p.chromium.launch(
            headless=False,
            args=['--disable-blink-features=AutomationControlled']
        )

        # Process each competitor endpoint serially to avoid rate limiting and allow debugging
        # Each endpoint gets its own page context for isolation
        results = []
        for endpoint in NEWS_ENDPOINTS:
            result = await process_endpoint(browser, endpoint)
            results.append(result)

        # Print consolidated results at the end for easy review
        print(f"\n{'='*100}", flush=True)
        print("FINAL RESULTS SUMMARY", flush=True)
        print('='*100, flush=True)

        for result in results:
            print(f"\n{result['name']} ({result['format']}) - {result['url']}", flush=True)

            if result['error']:
                print(f"   ERROR: {result['error']}", flush=True)
            elif result['articles']:
                print(f"   Found {len(result['articles'])} articles:", flush=True)
                for i, url in enumerate(result['articles'], 1):
                    print(f"      {i}. {url}", flush=True)
            else:
                print("   No articles found", flush=True)

        print(f"\n{'='*100}", flush=True)
        print(f"Validation Summary: Check output above for validation results", flush=True)
        print('='*100, flush=True)

        await browser.close()


if __name__ == "__main__":
    asyncio.run(main())