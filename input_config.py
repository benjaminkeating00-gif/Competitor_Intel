# ============================================================================
# SYSTEM CONFIGURATION
# ============================================================================

# Gemini AI Configuration
GEMINI_MODEL = 'gemini-2.5-flash'

# Article Selection Limits
MAX_ARTICLES_PER_COMPETITOR = 3
MAX_CANDIDATES_FOR_GEMINI = 50  # Top N candidates by position to send to Gemini
CANDIDATE_TEXT_PREVIEW_LENGTH = 100  # Characters of link text to show Gemini

# Feature Scraping Limits
MIN_PAGE_TEXT_LENGTH = 500  # Minimum text length for valid pages
MAX_PAGE_TEXT_LENGTH = 32000  # Maximum text length to process
MAX_PAGE_SUMMARY_INPUT_LENGTH = 8000  # Characters sent to Gemini for summarization
TEXT_PREVIEW_LENGTH = 100  # Characters shown in console previews

# Playwright Configuration
PLAYWRIGHT_HEADLESS = True
PLAYWRIGHT_PAGE_LOAD_TIMEOUT = 60000  # milliseconds
PLAYWRIGHT_WAIT_AFTER_LOAD = 7  # seconds - wait for dynamic content
PLAYWRIGHT_SCROLL_DELAY = 0.2  # seconds - delay between scroll actions
PLAYWRIGHT_FINAL_SCROLL_DELAY = 0.3  # seconds - final wait after scrolling
PLAYWRIGHT_LAZY_LOAD_DELAY_1 = 0.5  # seconds - first lazy load wait
PLAYWRIGHT_LAZY_LOAD_DELAY_2 = 0.5  # seconds - second lazy load wait

# HTTP Request Configuration
HTTP_REQUEST_TIMEOUT = 10  # seconds

# Rate Limiting / Delays
HIDDENLAYER_DELAY = 2  # seconds - special delay before processing HiddenLayer

# Output Configuration
OUTPUT_FOLDER = 'json_output'

# Debug Flags
DEBUG_NEWS_CANDIDATES = False  # Set True to print all link candidates with positions

# Gemini Generation Configuration
GEMINI_JSON_MODE_CONFIG = {
    "response_mime_type": "application/json"
}

# ============================================================================
# GEMINI PROMPTS
# ============================================================================

# Article Selection Prompt (used in gemini_article_selector.py)
ARTICLE_SELECTION_PROMPT = """You are analyzing a news/blog listing page for {competitor_name}.

Your task: Select the top {max_articles} ARTICLE-LIKE links from the candidate list based ONLY on VISUAL POSITION on the page.

ABSOLUTE RULE:
- The candidates are sorted by (y, x). Items at the top are earlier on the page.
- You MUST choose the first {max_articles} items in the list that look like real articles.
- "Real articles" means: content pieces, blog posts, press releases, newsroom items.
- Ignore ANY semantic signals of relevance or recency. VISUAL ORDER is the primary key.

SPECIAL CASE (Lakera only):
- If competitor_name contains "Lakera", an item is a valid article ONLY if its url or text contains the word "news".

SPECIAL CASE (Robust Intelligence only):
- If competitor_name contains "Robust", an item is valid only if its URL contains /blog-posts/. All other Robust Intelligence URLs must be ignored and treated as non-news.

SPECIAL CASE (Noma only):
- If competitor_name contains "Noma", an item is valid only if its URL contains /blog/. All other Noma URLs (such as /noma-labs/, /case-study/, or /news/) must be ignored and treated as non-news.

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
{candidate_list_json}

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
- All returned items must have distinct indices and distinct urls."""

# Link Filtering Prompt (used in scrape_features.py)
LINK_FILTER_PROMPT = """You are helping me choose which URLs to scrape for competitor "{competitor_name}"
for the service type "{service_type}".

The downstream model will use the scraped content to fill this schema:

- core_capacity: the primary function/capability this competitor offers for this service type.
- key_features: 3–5 concrete, product-level features of that capability.
- source_url: the single best URL to cite for this capability (it will be chosen from the URLs you pick).

From the list of URLs below, choose 8–12 that are the BEST sources to understand
this competitor's actual products and capabilities.

Guidelines:

1. Strongly prefer **specific product, solution, or platform pages** that describe
   one product or capability in detail (features, benefits, use cases, etc.).
   These often have paths like:
      /product/, /products/, /platform/, /solutions/,
      /ai-security/, /llm-security/, /model-security/, /genai-security/,
      /agents/, /firewall/, /monitoring/, /governance/, /trust/, /risk/

2. It is helpful to include:
   - At most ONE or TWO high-level overview pages (e.g., a main platform or AI security overview)
     *if* they clearly summarize what the company offers.
   - Several deeper, more specific product/solution pages that are clearly related
     to the service type "{service_type}" (e.g., AI model protection, LLM firewall, agentic AI security).

3. Avoid selecting:
   - The bare homepage ("/") unless there is no better product or solution page.
   - Generic listing/index pages like a top-level "/solutions", "/resources",
     or "/platform" index if more specific pages are available.
   - Careers, jobs, pricing-only, login, sign-up, docs/help/support, blog/news,
     press, legal, partners, events, webinars, or generic marketing pages.

Think about which 8–10 URLs you would actually want to read to answer:
"What does {competitor_name} offer for {service_type}, what are its core capabilities,
and what are the 3–5 most important features?"

Return ONLY the chosen URLs, one per line. No bullets, no numbering, no extra text.

List of URLs:
{url_list}"""

# Page Summarization Prompt (used in intel_scraper.py)
PAGE_SUMMARY_PROMPT = """You are analyzing a product page for competitor "{competitor_name}"
in the service type "{service_type}".

Below is cleaned HTML text from one of their product/platform pages.

Summarize this page in 3–5 concise sentences. Focus on:
- What specific product or capability is being described
- Key features, mechanisms, or functionalities
- Any unique value propositions or differentiators
- How it fits into the vendor's broader security/AI stack

Strict requirements:
- Be highly specific and technical.
- Prefer concrete details (capabilities, integrations, attack types, formats, frameworks).
- Do NOT produce generic statements like "an AI security platform" without details.
- Do NOT use vague marketing language ("world-class", "cutting-edge", etc.).
- If the page describes multiple components, capture the most central ones only.

HTML Content (from {page_url}):
{page_text}

Provide ONLY the summary. No preamble."""

# Intel Synthesis Prompt (used in intel_scraper.py)
INTEL_SYNTHESIS_PROMPT = """
You are synthesizing competitive intelligence for "{competitor_name}" in service type "{service_type}".

You will produce fields for a CompetitorIntel object using ONLY the information provided below.

==================== FEATURE SUMMARIES ====================
These are the summaries of all product/platform pages for this competitor.
Use them as the sole source of truth for core_capacity and key_features.

{feature_text}

======================== LATEST NEWS =======================
These are the structured news articles (most recent first).
Use them as the sole source of truth for latest_news_summary.

{news_text}

======================== TASK ===============================
Fill in the following fields for a CompetitorIntel object:

1. core_capacity:
   - 1–2 sentences.
   - Must capture the PRIMARY role or capability of the vendor
     based on the *combined* intent of all feature summaries.
   - Avoid vague terms like "comprehensive platform" or "end-to-end solution."
     Use concrete capabilities (e.g., red teaming, model scanning, runtime policy enforcement).

2. key_features:
   - 3–5 bullet-like strings, each 1–2 sentences.
   - Each feature MUST directly map to evidence in the FEATURE SUMMARIES.
   - Whenever possible, include:
     - the specific product/component name (e.g., Guardian, Recon, Layer),
     - concrete numbers (model formats, policies, attacks, etc.),
     - the specific threats or use cases covered.
   - Aim for high information density, not generic labels.
   - Avoid repeating the same capability across multiple bullets.
   - No vague terms like "comprehensive" or "end-to-end" unless followed by specific, concrete details.

3. latest_news_summary:
   - 1–2 sentences summarizing the most meaningful *top* news article.
   - Must reflect facts from the provided news_text only.

======================== RULES ==============================
- Do NOT invent features, architectures, threats, partnerships, or news events.
- Do NOT generalize beyond the provided summaries.
- Be specific, technical, and grounded.
- You do NOT need to fill latest_news_links. That field will be populated by the system.
- Output ONLY a JSON object matching the CompetitorIntel schema.
- No explanation, no commentary, no extra text.
"""

# Markdown Table Generation Prompt (used in intel_scraper.py)
MARKDOWN_TABLE_PROMPT = """You are creating a competitive intelligence comparison table in Markdown format.

Below is data for {num_competitors} competitors. Create a clean, well-formatted Markdown table with these columns:

| Competitor | Service Type | Core Capacity | Key Features | Latest News Summary |

Requirements:
- Use correct Markdown table syntax
- Keep each cell concise but accurate
- For Key Features, use either short bullet points (inside the cell) or semicolon-separated items
- Do not rewrite or embellish any data. Use only what is provided.
- Do not add commentary, headers, or explanations outside the table.
- The final output must be ONLY the Markdown table.

COMPETITOR DATA:
{all_data}

Output ONLY the Markdown table.
"""

# ============================================================================
# COMPETITOR DATA
# ============================================================================

COMPETITOR_MASTER_LIST = [

    # === NEW AI SECURITY COMPETITORS ===
    {
    "name": "Evo (Snyk)",
    "url": "https://snyk.io/news/snyk-launches-evo/",
    "service_type": "ai_code_risk_and_model_security",
    },

    {"name": "Protect AI / Palo Alto", 
     "url": "https://protectai.com", 
     "service_type": "ai_ml_security_platform"},

    {"name": "Mindgard", 
     "url": "https://mindgard.ai/", 
     "service_type": "ai_red_teaming"},

    {"name": "HiddenLayer", 
     "url": "https://hiddenlayer.com/", 
     "service_type": "ai_security_platform"},

    {"name": "CalypsoAI (F5)", 
     "url": "https://calypsoai.com", 
     "service_type": "llm_governance_protection"},

    {"name": "Lakera", 
     "url": "https://lakera.ai", 
     "service_type": "llm_security_firewall"},

    {"name": "Netskope", 
     "url": "https://netskope.com", 
     "service_type": "agentic_ai_security"},

    {"name": "Robust Intelligence", 
     "url": "https://robustintelligence.com", 
     "service_type": "model_monitoring_security"},

    {"name": "DeepKeep", 
     "url": "https://deepkeep.ai", 
     "service_type": "ml_pipeline_security"},

    {"name": "TrojAI", 
     "url": "https://troj.ai", 
     "service_type": "ai_model_integrity"},

    {"name": "FireTail", 
     "url": "https://firetail.ai", 
     "service_type": "genai_security_platform"},

    {"name": "Noma Security", 
     "url": "https://noma.security/", 
     "service_type": "ai_agent_security_platform"},
]
#protect ai's' news endpoint is actually a palo alto networks url

NEWS_ENDPOINTS = [
    {
    "name": "Evo (Snyk)",
    "url": "https://snyk.io/news/",
    "format": "pressroom",
    },
    {
        "name": "HiddenLayer",
        "url": "https://hiddenlayer.com/innovation-hub/category/in-the-news/",
        "format": "external_newsroom",
    },
    {
        "name": "Mindgard",
        "url": "https://mindgard.ai/learn/blog",
        "format": "blog",
    },
    {
        "name": "CalypsoAI (F5)",
        "url": "https://calypsoai.com/news/",
        "format": "mixed_feed",
    },
    {
        "name": "Lakera",
        "url": "https://www.lakera.ai/blog#news",
        "format": "blog",
    },
    {
        "name": "Protect AI / Palo Alto",
        "url": "https://www.paloaltonetworks.com/company/press?utm_source=chatgpt.com",
        "format": "pressroom",
    },
    {
        "name": "Netskope",
        "url": "https://www.netskope.com/company/newsroom/press",
        "format": "pressroom",
    },
    {
        "name": "Robust Intelligence",
        "url": "https://www.robustintelligence.com/company/blog",
        "format": "blog",
    },
    {
        "name": "DeepKeep",
        "url": "https://www.deepkeep.ai/blog",
        "format": "blog",
    },
    {
        "name": "TrojAI",
        "url": "https://www.troj.ai/resources/newsroom",
        "format": "external_newsroom",
    },
    {
        "name": "FireTail",
        "url": "https://www.firetail.ai/blog",
        "format": "blog",
    },
    {
        "name": "Noma Security",
        "url": "https://noma.security/blog/category/news/",
        "format": "blog",
    },
]

# VALIDATION: Known articles that MUST be found for each competitor
# This ensures our scraper isn't missing recent/important articles
KNOWN_ARTICLES = {
    "HiddenLayer": "https://hiddenlayer.com/innovation-hub/hiddenlayer-announces-aws-genai-integrations/",
    "Mindgard": "https://mindgard.ai/blog/google-antigravity-persistent-code-execution-vulnerability",
    "CalypsoAI (F5)": "https://calypsoai.com/news/f5-to-acquire-calypsoai-to-bring-advanced-ai-guardrails-to-large-enterprises/",
    "Lakera": "https://www.lakera.ai/news/lakera-black-hat-2025",
    "Protect AI / Palo Alto": "https://www.paloaltonetworks.com/company/press/2025/palo-alto-networks-to-present-at-upcoming-investor-event2",
    "Netskope": "https://www.netskope.com/press-releases/netskope-advances-the-safe-use-of-ai-agents-with-model-context-protocol-mcp-security-across-the-enterprise",
    "Robust Intelligence": "https://www.robustintelligence.com/blog-posts/extracting-training-data-from-chatbots",
    "DeepKeep": "https://www.deepkeep.ai/post/rotten-apple-spoils-the-image-generation",
    "TrojAI": "https://siliconangle.com/2025/11/13/trojai-launches-defend-mcp-secure-agentic-ai-workflows/",
    "FireTail": "https://www.firetail.ai/blog/whatsapp-with-these-apis",
    "Noma Security": "https://noma.security/blog/noma-security-named-2025-sinet16-innovator-for-ai-and-agent-security-platform/",
    "Evo (Snyk)": "https://snyk.io/news/snyk-and-cognition-partner-ai-accelerated-development/"
}

# Patterns for identifying article URLs
ARTICLE_PATTERNS = [
    '/blog', '/post', '/article', '/news', '/press',
    '/learn', '/resources', '/insights',
    '/innovation-hub',      # HiddenLayer
    '/in-the-news',         # HiddenLayer
    '/newsroom',            # Netskope, TrojAI
    '/news-press',          # Robust Intelligence
    '/press-releases',      # Netskope
]

# Patterns for filtering out non-article pages
NON_ARTICLE_PATTERNS = [
    '/tag', '/tags', '/categories',
    '/author', '/authors',
    '/about', '/contact', '/privacy', '/terms',
    '/login', '/signup', '/subscribe',
    '/search', '/archive',
    '/resources', '/modern-cyber-podcast'
    '/blog-post-categories',   # FireTail category pages
]


NON_FEATURE_PATTERNS = ["/blog","/news","/press","/insights","/events","/resources","/careers","/partners","/about","/case-study","/case-studies","/whitepaper","/posts","/announcements","/security-advisory","/innovation-hub/"]
