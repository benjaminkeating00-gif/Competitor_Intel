import os
import json
import re
import asyncio
from dotenv import load_dotenv
import google.generativeai as genai
from pydantic import BaseModel, Field

# Load environment variables
load_dotenv()


class NewsArticle(BaseModel):
    """Model for a single news article."""
    url: str = Field(description="The article URL")
    title: str = Field(description="The article title")
    date: str | None = Field(default=None, description="Publish date in YYYY-MM-DD format, or None if not found")
    rank: int = Field(description="Ranking by recency/position (1=most recent)")


class CompetitorNewsResult(BaseModel):
    """Model for news scraping results for a single competitor."""
    name: str = Field(description="Competitor name")
    url: str = Field(description="The news/blog source URL")
    articles: list[NewsArticle] = Field(description="List of selected news articles (max 3)")
    error: str | None = Field(default=None, description="Error message if scraping failed, None if successful")
    validation_passed: bool | None = Field(default=None, description="Whether known article validation passed (None if no validation configured)")

# Initialize Gemini client
genai.configure(api_key=os.getenv("GEMINI_API_KEY"))
model = genai.GenerativeModel('gemini-2.5-flash')


def select_articles_with_gemini(competitor_name: str, service_type: str, endpoint_url: str,
                                  candidates: list[dict], max_articles: int = 3) -> list[NewsArticle]:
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
    for i, candidate in enumerate(candidates[:50], 1):  # Limit to top 50 by position
        candidate_list.append({
            "index": i,
            "url": candidate['url'],
            "text": candidate['text'][:100] if candidate['text'] else "[no text]"
        })

    prompt = f"""You are analyzing a news/blog listing page for {competitor_name}.

Your task: Select the top {max_articles} ARTICLE-LIKE links from the candidate list based ONLY on VISUAL POSITION on the page.

ABSOLUTE RULE:
- The candidates are sorted by (y, x). Items at the top are earlier on the page.
- You MUST choose the first {max_articles} items in the list that look like real articles.
- "Real articles" means: content pieces, blog posts, press releases, newsroom items.
- Ignore ANY semantic signals of relevance or recency. VISUAL ORDER is the primary key.

SPECIAL CASE (Lakera only):
- If competitor_name contains "Lakera", an item is a valid article ONLY if its url or text contains the word "news".

SPECIAL CASE (Robust Intelligence only):
- If competitor_name contains “Robust”, an item is valid only if its URL contains /blog-posts/. All other Robust Intelligence URLs must be ignored and treated as non-news.

SPECIAL CASE (Noma only):
- If competitor_name contains “Noma”, an item is valid only if its URL contains /blog/. All other Noma URLs (such as /noma-labs/, /case-study/, or /news/) must be ignored and treated as non-news.

SPECIAL CASE (Snyk only):
- If competitor_name contains "Snyk" or "Evo", an item is valid ONLY if its URL contains /news/.
- All other Snyk URLs (e.g., /snyk-top-10/) must be ignored and treated as non-news.


VERY IMPORTANT:
Do NOT select:
- Navigation items (Home, About, Solutions, Products, etc.)
- Category/tag pages
- Index or listing pages
- Buttons ("Read more", "Learn more")
- Footer links
- Generic section headers

Do NOT reorder based on semantics, dates, titles, or URL content.
Only filter out items that are clearly NOT articles.

Your job is:
1. Scan the candidate list in order from index 1 downward.
2. Select the FIRST {max_articles} candidates that appear to be actual articles.
3. For each selected item, return:
   - index (from candidate list - these start at 1)
   - title (summarize link text into a readable title)
   - date:
    - If the link text or URL contains any clear date signal (e.g., "2025-11-28", "Nov 21, 2025", "2025", or "2025-11"), extract it.
    - When possible, normalize to ISO format "YYYY-MM-DD".
    - If the exact day cannot be inferred, you may return a partial date such as "2025" or "2025-11".
    - If you see no date at all, return null.

   - rank (1 = highest on page, 2 = second highest, etc.)

Candidates (index, url, text):
{json.dumps(candidate_list, indent=2)}

Output format (JSON ONLY - no markdown, no code blocks, no explanation):
[
  {{"index": 1, "title": "...", "date": null, "rank": 1}},
  {{"index": 3, "title": "...", "date": null, "rank": 2}},
  {{"index": 5, "title": "...", "date": null, "rank": 3}}
]

CRITICAL:
- Never choose a candidate lower in the list if a valid article appears above it.
- Never invent indices, URLs, or dates.
- Never reorder based on relevance or recency. Position is the sole ranking rule.
- Return exactly {max_articles} articles (or fewer if not enough valid articles exist).
- Never return two results with the same url. If multiple candidates share the same url, treat them as one article and choose only the candidate with the lowest index.
- All returned items must have distinct indices and distinct urls.
"""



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


async def process_all_endpoints(playwright_results: list[dict], max_articles: int = 3) -> list[CompetitorNewsResult]:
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

        # Call Gemini to select articles (run in thread since Gemini SDK is synchronous)
        articles = await asyncio.to_thread(
            select_articles_with_gemini,
            competitor_name=competitor_name,
            service_type="AI/Application Security",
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

    gemini_results = await process_all_endpoints(playwright_results, max_articles=3)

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
