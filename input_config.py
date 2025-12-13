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
