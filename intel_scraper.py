import asyncio
import os
import json
from dotenv import load_dotenv
import google.generativeai as genai

from gemini_article_selector import process_all_endpoints
from get_latest_news import process_endpoint
from playwright.async_api import async_playwright
from data_models import CompetitorIntel
from input_config import (
    COMPETITOR_MASTER_LIST, NEWS_ENDPOINTS, NON_FEATURE_PATTERNS,
    GEMINI_MODEL, MAX_ARTICLES_PER_COMPETITOR, MAX_PAGE_SUMMARY_INPUT_LENGTH,
    PLAYWRIGHT_HEADLESS, HIDDENLAYER_DELAY, OUTPUT_FOLDER,
    GEMINI_JSON_MODE_CONFIG,
    PAGE_SUMMARY_PROMPT, INTEL_SYNTHESIS_PROMPT, MARKDOWN_TABLE_PROMPT
)
from scrape_features import scrape_all_feature_pages
from datetime import datetime


# Load environment and configure Gemini
load_dotenv()
genai.configure(api_key=os.getenv("GEMINI_API_KEY"))


async def _collect_news_candidates(endpoint):
    """Helper function to collect news candidates with Playwright."""
    async with async_playwright() as p:
        browser = await p.chromium.launch(
            headless=PLAYWRIGHT_HEADLESS,
            args=['--disable-blink-features=AutomationControlled']
        )

        # Collect candidates with Playwright
        playwright_result = await process_endpoint(browser, endpoint)
        await browser.close()

    return playwright_result


async def get_latest_news(news_endpoint: dict):
    """Get latest news for a single competitor.

    Args:
        news_endpoint: Dict with 'name', 'url', 'format' keys from NEWS_ENDPOINTS
    """

    print(f"\n[get_latest_news] Fetching news for {news_endpoint['name']}...")

    playwright_result = await _collect_news_candidates(news_endpoint)

    # Select articles with Gemini
    if playwright_result['error']:
        from data_models import CompetitorNewsResult
        return CompetitorNewsResult(
            name=news_endpoint['name'],
            url=news_endpoint['url'],
            articles=[],
            error=playwright_result['error'],
            validation_passed=playwright_result['validation_passed']
        )

    # Process with Gemini selector
    gemini_results = await process_all_endpoints([playwright_result], max_articles=MAX_ARTICLES_PER_COMPETITOR)

    return gemini_results[0]


async def get_competitor_features(competitor: dict):
    """Get product features for a single competitor.

    Args:
        competitor: Dict with 'name', 'url', 'service_type' keys from COMPETITOR_MASTER_LIST
    """
    competitor_name = competitor['name']

    print(f"\n[get_competitor_features] Scraping features for {competitor_name}...")

    # Run synchronously (scrape_all_feature_pages is sync)
    pages, total = await asyncio.to_thread(scrape_all_feature_pages, competitor)

    # Filter out non-product pages
    filtered_pages = [page for page in pages if not any(pattern in page.source_url for pattern in NON_FEATURE_PATTERNS)]

    print(f"  [{competitor_name}] Kept {len(filtered_pages)}/{len(pages)} product pages after filtering")

    return {
        'name': competitor_name,
        'pages': filtered_pages,
        'total': total
    }


# ============================================================================
# ORCHESTRATOR FUNCTIONS - Multi-Step Workflow for Building CompetitorIntel
# ============================================================================

async def summarize_single_page(page, competitor_name: str, service_type: str) -> str:
    """Summarize a single HTML page into 3-5 sentences using Gemini."""

    prompt = PAGE_SUMMARY_PROMPT.format(
        competitor_name=competitor_name,
        service_type=service_type,
        page_url=page.source_url,
        page_text=page.text[:MAX_PAGE_SUMMARY_INPUT_LENGTH]
    )

    model = genai.GenerativeModel(GEMINI_MODEL)
    response = await asyncio.to_thread(model.generate_content, prompt)

    return response.text.strip()


async def summarize_all_pages(competitor_name: str, service_type: str, pages: list) -> dict:
    """
    Step 1: Use Gemini to summarize each HTML page into digestible chunks.

    Takes raw HTML pages and makes 10 Gemini calls (one per page) in parallel to create
    concise summaries. Returns dict mapping page URL to summary.
    """
    print(f"\n[summarize_pages] Processing {len(pages)} pages for {competitor_name} in parallel...")

    # Summarize all pages in parallel
    tasks = [summarize_single_page(page, competitor_name, service_type) for page in pages]
    summary_results = await asyncio.gather(*tasks)

    # Build the summaries dict
    summaries = {}
    for page, summary in zip(pages, summary_results):
        summaries[page.source_url] = summary
        print(f"\n  [{competitor_name}] {page.source_url}")
        print(f"  {summary}")

    print(f"[summarize_pages] Completed {len(summaries)} summaries for {competitor_name}")
    return summaries


async def synthesize_competitor_intel(competitor: dict, feature_summaries: dict, news_result) -> CompetitorIntel:
    """
    Use Gemini to synthesize final CompetitorIntel from feature summaries and news.

    Returns a structured CompetitorIntel object.
    """
    competitor_name = competitor['name']
    service_type = competitor['service_type']

    print(f"\n[synthesize_intel] Synthesizing CompetitorIntel for {competitor_name}...")

    # Build feature summaries section
    feature_text = "\n\n".join([f"URL: {url}\n{summary}" for url, summary in feature_summaries.items()])

    # Build news section
    if news_result.error:
        news_text = f"News unavailable: {news_result.error}"
    else:
        news_items = [f"- {article.title} ({article.url})" for article in news_result.articles]
        news_text = "\n".join(news_items)

    prompt = INTEL_SYNTHESIS_PROMPT.format(
        competitor_name=competitor_name,
        service_type=service_type,
        feature_text=feature_text,
        news_text=news_text
    )


    model = genai.GenerativeModel(
        GEMINI_MODEL,
        generation_config={**GEMINI_JSON_MODE_CONFIG, "response_schema": CompetitorIntel}
    )

    response = await asyncio.to_thread(model.generate_content, prompt)

    # Parse JSON and populate system-managed fields
    intel_data = json.loads(response.text)
    intel_data['source_url'] = competitor['url']

    # Populate latest_news_links from scraped news articles
    if news_result.error or not news_result.articles:
        intel_data['latest_news_links'] = []
    else:
        top_links = [article.url for article in news_result.articles][:3]
        intel_data['latest_news_links'] = top_links

    intel = CompetitorIntel.model_validate(intel_data)

    print(f"[synthesize_intel] Successfully synthesized intel for {competitor_name}")
    return intel


async def generate_final_markdown_report(intel_list: list[CompetitorIntel]) -> str:
    """Generate a Markdown comparison table from CompetitorIntel objects using Gemini."""

    # Build data section for the prompt
    competitor_data = []
    for intel in intel_list:
        key_features_str = "\n".join([f"  - {feature}" for feature in intel.key_features])
        competitor_data.append(f"""
Competitor: {intel.competitor_name}
Service Type: {intel.service_type}
Core Capacity: {intel.core_capacity}
Key Features:
{key_features_str}
Latest News Summary: {intel.latest_news_summary}
""")

    all_data = "\n---\n".join(competitor_data)

    prompt = MARKDOWN_TABLE_PROMPT.format(
        num_competitors=len(intel_list),
        all_data=all_data
    )

    model = genai.GenerativeModel(GEMINI_MODEL)
    response = await asyncio.to_thread(model.generate_content, prompt)

    return response.text.strip()


async def process_single_competitor(competitor: dict) -> CompetitorIntel:
    """Process a single competitor: scrape, summarize, and synthesize."""
    print(f"\n{'='*80}")
    print(f"Processing {competitor['name']}")
    print(f"{'='*80}")

    # Get features and news in parallel
    news_endpoint = next((e for e in NEWS_ENDPOINTS if e['name'] == competitor['name']), None)

    if news_endpoint:
        features, news = await asyncio.gather(
            get_competitor_features(competitor),
            get_latest_news(news_endpoint)
        )
    else:
        # No news endpoint - just get features
        features = await get_competitor_features(competitor)
        from data_models import CompetitorNewsResult
        news = CompetitorNewsResult(
            name=competitor['name'],
            url='',
            articles=[],
            error='No news endpoint configured',
            validation_passed=None
        )

    # Summarize pages
    summaries = await summarize_all_pages(
        competitor['name'],
        competitor['service_type'],
        features['pages']
    )

    # Synthesize intel
    intel = await synthesize_competitor_intel(competitor, summaries, news)
    return intel


async def build_all_competitor_intel():
    """Build CompetitorIntel for all competitors in parallel and save to JSON."""
    # Separate HiddenLayer from other competitors
    hiddenlayer = next((c for c in COMPETITOR_MASTER_LIST if c['name'] == 'HiddenLayer'), None)
    other_competitors = [c for c in COMPETITOR_MASTER_LIST if c['name'] != 'HiddenLayer']

    results = []

    # Process HiddenLayer first with delay
    if hiddenlayer:
        print(f"Processing HiddenLayer separately first...")
        await asyncio.sleep(HIDDENLAYER_DELAY)
        hiddenlayer_result = await process_single_competitor(hiddenlayer)
        results.append(hiddenlayer_result)

    # Process all other competitors in parallel
    print(f"\nProcessing {len(other_competitors)} remaining competitors in parallel...")
    tasks = [process_single_competitor(competitor) for competitor in other_competitors]
    other_results = await asyncio.gather(*tasks)
    results.extend(other_results)

    # Create output folder if it doesn't exist
    os.makedirs(OUTPUT_FOLDER, exist_ok=True)

    # Write to JSON with timestamp in the output folder
    timestamp = datetime.now().strftime('%Y-%m-%d_%H-%M-%S')
    output_file = os.path.join(OUTPUT_FOLDER, f'competitor_intel_{timestamp}.json')
    with open(output_file, 'w') as f:
        json.dump([intel.model_dump() for intel in results], f, indent=2)

    print(f"\n{'='*80}")
    print(f"Done! Wrote {len(results)} competitor intel reports to {output_file}")

    return results, output_file


async def main():
    results, json_file = await build_all_competitor_intel()


if __name__ == "__main__":
    asyncio.run(main())


