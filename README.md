# Competitor Intelligence Scraper

Automated competitive intelligence gathering using Playwright and Gemini AI.

## Setup

1. Install dependencies:
   ```bash
   pip install -r requirements.txt
   playwright install chromium
   ```

2. Configure environment:
   ```bash
   cp .env.example .env
   # Edit .env and add your GEMINI_API_KEY
   ```

3. Configure competitors in `input_config.py`

## Usage

Run the main scraper: `python intel_scraper.py`
