import os
import json
import re
import asyncio
from dotenv import load_dotenv
import google.generativeai as genai

from data_models import NewsArticle, CompetitorNewsResult
from input_config import (
    COMPETITOR_MASTER_LIST, GEMINI_MODEL, MAX_ARTICLES_PER_COMPETITOR,
    MAX_CANDIDATES_FOR_GEMINI, CANDIDATE_TEXT_PREVIEW_LENGTH,
    ARTICLE_SELECTION_PROMPT
)

# Load environment variables
load_dotenv()

# Initialize Gemini client
genai.configure(api_key=os.getenv("GEMINI_API_KEY"))
model = genai.GenerativeModel(GEMINI_MODEL)

# Create service type lookup from COMPETITOR_MASTER_LIST
SERVICE_TYPE_LOOKUP = {comp['name']: comp['service_type'] for comp in COMPETITOR_MASTER_LIST}


def select_articles_with_gemini(competitor_name: str, service_type: str, endpoint_url: str,
                                  candidates: list[dict], max_articles: int = MAX_ARTICLES_PER_COMPETITOR) -> list[NewsArticle]:
    """
    Use Gemini to intelligently select the top N most recent news articles from candidates.

    Args:
        competitor_name: Name of the competitor
        service_type: Type of service (e.g., "AI-SPM", "appsec_platform")
        endpoint_url: The news/blog page URL
        candidates: List of candidate dicts with keys: url, text, x, y
        max_articles: Maximum number of articles to select (default 3)

    Returns:
        List of selected article dicts with keys:
            - url: Article URL (validated against candidate list)
            - title: Inferred article title
            - date: Inferred publish date in YYYY-MM-DD format (or None)
            - rank: 1-based ranking (1 = most recent/relevant)
    """

    if not candidates:
        return []

    # Format candidates for Gemini (compact, JSON-friendly)
    candidate_list = []
    for i, candidate in enumerate(candidates[:MAX_CANDIDATES_FOR_GEMINI], 1):
        candidate_list.append({
            "index": i,
            "url": candidate['url'],
            "text": candidate['text'][:CANDIDATE_TEXT_PREVIEW_LENGTH] if candidate['text'] else "[no text]"
        })

    prompt = ARTICLE_SELECTION_PROMPT.format(
        competitor_name=competitor_name,
        max_articles=max_articles,
        candidate_list_json=json.dumps(candidate_list, indent=2)
    )



    try:
        response = model.generate_content(prompt)
        result_text = response.text.strip()

        # Extract JSON (handle markdown code blocks if present)
        json_match = re.search(r'\[.*\]', result_text, re.DOTALL)
        if not json_match:
            print(f"  WARNING: Could not find JSON array in Gemini response for {competitor_name}")
            return []

        selected = json.loads(json_match.group(0))

        # Validate and map back to original URLs
        candidate_url_map = {c['url']: c for c in candidates}
        validated_articles = []

        for item in selected:
            # Validate required fields
            if 'index' not in item or 'title' not in item:
                continue

            # Get the URL from the candidate list by index
            idx = item['index']
            if idx < 1 or idx > len(candidate_list):
                print(f"  WARNING: Invalid index {idx} from Gemini (out of range)")
                continue

            candidate = candidate_list[idx - 1]  # Convert 1-based to 0-based
            url = candidate['url']

            # Validate URL is in original candidate list
            if url not in candidate_url_map:
                print(f"  WARNING: URL {url} not in candidate list")
                continue

            validated_articles.append(NewsArticle(
                url=url,
                title=item['title'],
                date=item.get('date'),
                rank=item.get('rank', len(validated_articles) + 1)
            ))

        # Sort by rank
        validated_articles.sort(key=lambda x: x.rank)

        return validated_articles[:max_articles]

    except json.JSONDecodeError as e:
        print(f"  ERROR: Failed to parse Gemini JSON response for {competitor_name}: {e}")
        return []
    except Exception as e:
        print(f"  ERROR: Gemini processing failed for {competitor_name}: {e}")
        return []


async def process_all_endpoints(playwright_results: list[dict], max_articles: int = MAX_ARTICLES_PER_COMPETITOR) -> list[CompetitorNewsResult]:
    """
    Process all Playwright collector results with Gemini article selection (in parallel).

    Args:
        playwright_results: List of results from get_latest_news.py main()
        max_articles: Maximum articles to select per competitor

    Returns:
        List of CompetitorNewsResult objects with selected news articles
    """

    async def process_single(playwright_result):
        """Process a single endpoint with Gemini (runs in thread pool)."""
        competitor_name = playwright_result['name']

        print(f"\nProcessing {competitor_name} with Gemini...")

        # Skip if Playwright collection failed
        if playwright_result['error']:
            print(f"  Skipped: {playwright_result['error']}")
            return CompetitorNewsResult(
                name=competitor_name,
                url=playwright_result['url'],
                articles=[],
                error=playwright_result['error'],
                validation_passed=playwright_result['validation_passed']
            )

        candidates = playwright_result['candidates']
        print(f"  Gemini analyzing {len(candidates)} candidates...")

        # Look up service type from COMPETITOR_MASTER_LIST
        service_type = SERVICE_TYPE_LOOKUP.get(competitor_name, "AI/Application Security")

        # Call Gemini to select articles (run in thread since Gemini SDK is synchronous)
        articles = await asyncio.to_thread(
            select_articles_with_gemini,
            competitor_name=competitor_name,
            service_type=service_type,
            endpoint_url=playwright_result['url'],
            candidates=candidates,
            max_articles=max_articles
        )

        print(f"\n  [{competitor_name}] Selected {len(articles)} articles from {playwright_result['url']}")
        for article in articles:
            date_str = article.date if article.date else "no date"
            print(f"    {article.rank}. {article.title} ({date_str})")
            print(f"       URL: {article.url}")

        return CompetitorNewsResult(
            name=competitor_name,
            url=playwright_result['url'],
            articles=articles,
            error=None,
            validation_passed=playwright_result['validation_passed']
        )

    # Process all endpoints in parallel
    tasks = [process_single(playwright_result) for playwright_result in playwright_results]
    results = await asyncio.gather(*tasks)

    return list(results)


async def main():
    """
    Main entry point: run Playwright collector, then Gemini selection.
    """
    from get_latest_news import main as collect_candidates

    print("="*80)
    print("STEP 1: Collecting link candidates with Playwright")
    print("="*80)

    playwright_results = await collect_candidates()

    print("\n" + "="*80)
    print("STEP 2: Selecting articles with Gemini (parallel)")
    print("="*80)

    gemini_results = await process_all_endpoints(playwright_results, max_articles=MAX_ARTICLES_PER_COMPETITOR)

    print("\n" + "="*80)
    print("FINAL SUMMARY")
    print("="*80)

    for result in gemini_results:
        status = "✓" if result.validation_passed else "✗" if result.validation_passed is False else "-"
        print(f"\n{result.name} [{status}]")

        if result.error:
            print(f"  ERROR: {result.error}")
        elif result.articles:
            for article in result.articles:
                date_str = f" | {article.date}" if article.date else ""
                print(f"  {article.rank}. {article.title}{date_str}")
                print(f"     {article.url}")
        else:
            print("  No articles selected")

    print("\n" + "="*80)
    print("Complete!")
    print("="*80)

    return gemini_results


if __name__ == "__main__":
    import asyncio
    asyncio.run(main())
