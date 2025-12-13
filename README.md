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

3. Review and customize competitors in `input_config.py`
   - Competitor list and news endpoints are already configured
   - Modify `COMPETITOR_MASTER_LIST` to add/remove competitors
   - Update system parameters in the configuration section as needed

## Usage

Run the main scraper: `python intel_scraper.py`
