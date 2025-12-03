COMPETITOR_MASTER_LIST = [
    {"name": "Company A", "url": "https://example-company-a.com/", "service_type": "appsec_platform"},
    {"name": "Company B", "url": "https://example-company-b.com/", "service_type": "sca"},
    {"name": "Company C", "url": "https://example-company-c.com/", "service_type": "sast"},
    # Add more competitors here following the same structure
]

NEWS_ENDPOINTS = [
    {
        "name": "Company A",
        "url": "https://example-company-a.com/blog",
        "format": "blog",  # Options: blog, pressroom, external_newsroom, mixed_feed
    },
    {
        "name": "Company B",
        "url": "https://example-company-b.com/newsroom",
        "format": "external_newsroom",
    },
    {
        "name": "Company C",
        "url": "https://example-company-c.com/press",
        "format": "pressroom",
    },
    # Add more news endpoints here following the same structure
]

# VALIDATION: Known articles that MUST be found for each competitor
# This ensures our scraper isn't missing recent/important articles
KNOWN_ARTICLES = {
    "Company A": "https://example-company-a.com/blog/example-article-1",
    "Company B": "https://example-company-b.com/news/example-article-2",
    "Company C": "https://example-company-c.com/press/example-article-3",
    # Add known articles for validation here
}

# Patterns for identifying article URLs
ARTICLE_PATTERNS = [
    '/blog', '/post', '/article', '/news', '/press',
    '/learn', '/resources', '/insights',
    '/innovation-hub',
    '/in-the-news',
    '/newsroom',
    '/news-press',
    '/press-releases',
    # Add custom patterns for your competitors if necessary
]

# Patterns for filtering out non-article pages
NON_ARTICLE_PATTERNS = [
    '/tag', '/tags', '/categories',
    '/author', '/authors',
    '/about', '/contact', '/privacy', '/terms',
    '/login', '/signup', '/subscribe',
    '/search', '/archive',
    '/blog-post-categories',
    # Add custom filter patterns for your competitors if necessary
]
