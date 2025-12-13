# Competitor Intelligence Scraper

Automated competitive intelligence gathering using Playwright and Gemini AI.

## What This Does

This tool scrapes competitor websites to gather:
- Latest news articles and announcements
- Product features and capabilities
- Marketing messaging and positioning

It uses Gemini AI to intelligently filter content, extract structured data, and generate a consolidated JSON report.

---

## File Structure

```
FINAL_Competitor_Intel/
├── intel_scraper.py              # Main pipeline orchestrator
├── get_latest_news.py            # News article scraping (Playwright)
├── gemini_article_selector.py    # AI-powered article filtering
├── scrape_features.py            # Product page scraping
├── input_config.py               # All configuration (competitors, endpoints, tuning)
├── data_models.py                # Pydantic models for validation
├── requirements.txt              # Python dependencies
├── .env                          # Your API keys (gitignored, you create this)
├── .env.example                  # Template for .env
└── README.md                     # This file
```

**Output**: `json_output/competitor_intel_YYYYMMDD_HHMMSS.json`

---

## Setup

### 1. Create Virtual Environment

```bash
python -m venv venv
venv\Scripts\activate    # Windows
source venv/bin/activate # Mac/Linux
```

### 2. Install Dependencies

```bash
pip install -r requirements.txt
```

### 3. Install Playwright Browser

```bash
playwright install chromium
```

This downloads the Chromium browser that Playwright controls.

### 4. Configure Environment Variables

```bash
cp .env.example .env
```

Edit `.env` and add your **Gemini API key**:

```
GEMINI_API_KEY=your_actual_key_here
```

Get your key from: https://aistudio.google.com/app/apikey

### 5. Review Configuration

Open `input_config.py` and review:
- `COMPETITOR_MASTER_LIST` - list of competitors to track
- `NEWS_ENDPOINTS` - where to scrape news from
- System parameters (timeouts, limits, model names)

You can run with the default config or customize as needed.

---

## Usage

### Run Full Pipeline

```bash
python intel_scraper.py
```

This will:
1. Scrape news articles from all competitors
2. Filter articles using Gemini AI
3. Scrape product feature pages
4. Extract structured data with AI
5. Generate final JSON report in `json_output/`

### Run Individual Components

**News scraping only:**
```bash
python get_latest_news.py
```

**Article selection only:**
```bash
python gemini_article_selector.py
```

**Feature scraping only:**
```bash
python scrape_features.py
```

---

## Expected Output

The main pipeline generates:
```
json_output/competitor_intel_20250213_143022.json
```

Structure:
```json
{
  "competitors": [
    {
      "name": "CompetitorName",
      "service_type": "AI Security",
      "news_articles": [
        {
          "title": "Article Title",
          "url": "https://...",
          "summary": "AI-generated summary",
          "date": "2025-02-10"
        }
      ],
      "core_capacity": "Primary product capability",
      "key_features": [
        "Feature 1",
        "Feature 2",
        "Feature 3"
      ],
      "feature_source_url": "https://..."
    }
  ]
}
```

---

## Troubleshooting

### `GEMINI_API_KEY not found`
- Make sure `.env` exists in the project root
- Check that `GEMINI_API_KEY=your_key` is set (no quotes, no spaces)
- Verify the key is valid at https://aistudio.google.com

### `playwright._impl._errors.Error: Executable doesn't exist`
- Run `playwright install chromium`
- Ensure you're in the correct virtual environment

### `robots.txt blocked`
- Some sites block bots in robots.txt
- The scraper respects this and skips those pages
- Check `input_config.py` to adjust `SCRAPER_USER_AGENT` if needed

### `Timeout waiting for page to load`
- Increase `PLAYWRIGHT_PAGE_LOAD_TIMEOUT` in `input_config.py`
- Some sites take longer to load dynamic content

### Rate limiting / 429 errors
- Add delays in `input_config.py` (e.g., `HIDDENLAYER_DELAY`)
- Reduce concurrency if scraping too fast

---

## Configuration Reference

Key settings in `input_config.py`:

| Setting | Default | Purpose |
|---------|---------|---------|
| `GEMINI_MODEL` | `gemini-2.5-flash` | AI model for content analysis |
| `MAX_ARTICLES_PER_COMPETITOR` | `3` | How many news articles to keep |
| `PLAYWRIGHT_HEADLESS` | `True` | Run browser invisibly |
| `PLAYWRIGHT_PAGE_LOAD_TIMEOUT` | `60000` | Max wait for page (ms) |
| `HTTP_REQUEST_TIMEOUT` | `10` | Timeout for HTTP requests (s) |
| `OUTPUT_FOLDER` | `json_output` | Where to save results |

See the file for full list of tunable parameters.

---

## Notes

- The scraper respects `robots.txt` by default
- All AI prompts and parameters are in `input_config.py` for easy tuning
- News scraping uses Playwright (browser automation) to handle JavaScript-heavy sites
- Feature scraping uses basic HTTP requests (faster, simpler)
- All competitor data and endpoints are configured in `input_config.py` (not gitignored)
