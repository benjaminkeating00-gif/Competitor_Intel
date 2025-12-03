import os
import json
import re
from dotenv import load_dotenv
import google.generativeai as genai

# Load environment variables
load_dotenv()

# Initialize Gemini client
genai.configure(api_key=os.getenv("GEMINI_API_KEY"))
model = genai.GenerativeModel('gemini-2.5-flash')


def select_articles_with_gemini(competitor_name: str, service_type: str, endpoint_url: str,
                                  candidates: list[dict], max_articles: int = 3) -> list[dict]:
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

    prompt = f"""You are analyzing a news/blog listing page for {competitor_name}, a company in the {service_type} space.

Your task: Select the {max_articles} MOST RECENT news articles or press releases about {competitor_name}.

Context:
- Source page: {endpoint_url}
- The candidates below are visible links from this page, sorted by visual position (top to bottom)
- Higher-positioned links are typically more recent on blog/news pages

Candidates (index, url, link text):
{json.dumps(candidate_list, indent=2)}

Instructions:
1. Identify the {max_articles} most recent articles about {competitor_name}'s products, announcements, or press coverage
2. Prioritize:
   - News/press releases about AI security, application security, or new product features
   - Recent company announcements, funding rounds, partnerships
   - Articles with visible dates (if link text contains dates, use that as a signal)
3. EXCLUDE:
   - Navigation links (Home, About, Contact, Pricing, etc.)
   - Resource pages, documentation, generic "Blog" or "News" index pages
   - Case studies, webinars, events (unless they're major announcements)
4. For each selected article, infer:
   - title: A concise, human-readable title based on the link text
   - date: If you can infer a publish date from the link text or URL, provide it in YYYY-MM-DD format. Otherwise, use null.
5. Rank articles from most recent (rank 1) to least recent (rank {max_articles})

Output format (VERY IMPORTANT):
Return ONLY valid JSON. No markdown, no code blocks, no explanation. Just this structure:
[
  {{"index": <index from candidate list>, "title": "...", "date": "YYYY-MM-DD or null", "rank": 1}},
  {{"index": <index from candidate list>, "title": "...", "date": "YYYY-MM-DD or null", "rank": 2}},
  ...
]

CRITICAL RULES:
- "index" MUST match an index from the candidate list above
- Return AT MOST {max_articles} articles
- If you can't confidently identify {max_articles} real articles, return fewer
- NEVER invent URLs or indices that don't exist in the candidate list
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

            validated_articles.append({
                'url': url,
                'title': item['title'],
                'date': item.get('date'),
                'rank': item.get('rank', len(validated_articles) + 1)
            })

        # Sort by rank
        validated_articles.sort(key=lambda x: x['rank'])

        return validated_articles[:max_articles]

    except json.JSONDecodeError as e:
        print(f"  ERROR: Failed to parse Gemini JSON response for {competitor_name}: {e}")
        return []
    except Exception as e:
        print(f"  ERROR: Gemini processing failed for {competitor_name}: {e}")
        return []


def process_all_endpoints(playwright_results: list[dict], max_articles: int = 3) -> list[dict]:
    """
    Process all Playwright collector results with Gemini article selection.

    Args:
        playwright_results: List of results from get_latest_news.py main()
        max_articles: Maximum articles to select per competitor

    Returns:
        List of dicts with keys:
            - name: Competitor name
            - url: Source endpoint URL
            - articles: List of selected article dicts (url, title, date, rank)
            - error: Error message if any
            - validation_passed: Whether known article validation passed (from Playwright)
    """

    results = []

    for pw_result in playwright_results:
        competitor_name = pw_result['name']

        print(f"\nProcessing {competitor_name} with Gemini...")

        # Skip if Playwright collection failed
        if pw_result['error']:
            results.append({
                'name': competitor_name,
                'url': pw_result['url'],
                'articles': [],
                'error': pw_result['error'],
                'validation_passed': pw_result['validation_passed']
            })
            print(f"  Skipped: {pw_result['error']}")
            continue

        candidates = pw_result['candidates']
        print(f"  Gemini analyzing {len(candidates)} candidates...")

        # Call Gemini to select articles
        # Note: service_type would ideally come from input_config, but we can infer or skip
        articles = select_articles_with_gemini(
            competitor_name=competitor_name,
            service_type="AI/Application Security",  # Generic - could be passed in
            endpoint_url=pw_result['url'],
            candidates=candidates,
            max_articles=max_articles
        )

        print(f"  Selected {len(articles)} articles")
        for article in articles:
            date_str = article['date'] if article['date'] else "no date"
            print(f"    {article['rank']}. {article['title']} ({date_str})")

        results.append({
            'name': competitor_name,
            'url': pw_result['url'],
            'articles': articles,
            'error': None,
            'validation_passed': pw_result['validation_passed']
        })

    return results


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
    print("STEP 2: Selecting articles with Gemini")
    print("="*80)

    gemini_results = process_all_endpoints(playwright_results, max_articles=3)

    print("\n" + "="*80)
    print("FINAL SUMMARY")
    print("="*80)

    for result in gemini_results:
        status = "✓" if result['validation_passed'] else "✗" if result['validation_passed'] is False else "-"
        print(f"\n{result['name']} [{status}]")

        if result['error']:
            print(f"  ERROR: {result['error']}")
        elif result['articles']:
            for article in result['articles']:
                date_str = f" | {article['date']}" if article['date'] else ""
                print(f"  {article['rank']}. {article['title']}{date_str}")
                print(f"     {article['url']}")
        else:
            print("  No articles selected")

    print("\n" + "="*80)
    print("Complete!")
    print("="*80)

    return gemini_results


if __name__ == "__main__":
    import asyncio
    asyncio.run(main())
