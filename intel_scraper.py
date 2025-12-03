import asyncio
from gemini_article_selector import process_all_endpoints
from scrape_features import main as scrape_features


async def get_latest_news():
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


async def main():
    """
    Main orchestrator: runs both feature scraping and news collection.
    Returns a complete competitor intelligence report.
    """
    print("\n" + "="*80)
    print("COMPETITOR INTELLIGENCE SCRAPER")
    print("="*80)

    # Step 1: Scrape product features
    print("\n[PHASE 1] Scraping competitor product features...")
    feature_results = await scrape_features()

    # Step 2: Collect latest news
    print("\n[PHASE 2] Collecting latest news and press releases...")
    news_results = await get_latest_news()

    print("\n" + "="*80)
    print("INTELLIGENCE GATHERING COMPLETE")
    print("="*80)

    return {
        'features': feature_results,
        'news': news_results
    }


if __name__ == "__main__":
    asyncio.run(main())
