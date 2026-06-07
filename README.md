# Telegram-Bot

Automated news aggregation and Telegram channel publishing bot. Scrapes RSS feeds from multiple sources, classifies articles by category, rephrases content using AI, and dispatches to Telegram channels.

## Features

- **Multi-source scraping** — Cointelegraph, Blockworks, CNBC, Medical News Today
- **Keyword-based classification** — Categories: World News, Politics, Technology, Business, Health, Uncategorized
- **AI rephrasing** — Fallback chain: Gemini → OpenRouter (GPT-4o-mini) → Grok (xAI) → truncated fallback
- **Telegram dispatch** — Routes articles to channel-specific Telegram groups/bots
- **Duplicate detection** — Prevents reposting the same article to the same channel
- **Dashboard** — Streamlit web UI for monitoring and management
- **REST API** — FastAPI endpoints for programmatic access
- **Automated scheduling** — Hourly pipeline via APScheduler

## Project Structure

```
telegram_news_bot/
├── api/            # FastAPI REST API
│   └── routes/     # CRUD endpoints for articles, sources, channels, etc.
├── dashboard/      # Streamlit monitoring dashboard
├── database/       # Supabase client and query layer
├── scheduler/      # APScheduler pipeline orchestration
├── scrapers/       # RSS feed scrapers per source
├── services/       # Core business logic
│   ├── rephraser.py   # AI rephrasing with multi-provider fallback
│   ├── dispatcher.py  # Telegram message dispatch
│   ├── classifier.py  # Keyword-based category classifier
│   └── cleaner.py     # HTML/text cleaning utilities
├── tests/          # Pytest test suite
└── utils/          # Config and logging
```

## Setup

1. **Clone and install dependencies:**
   ```bash
   pip install -r telegram_news_bot/requirements.txt
   ```

2. **Configure environment variables** in `.env`:
   ```
   SUPABASE_URL=...
   SUPABASE_KEY=...
   TELEGRAM_BOT_TOKEN=...
   GEMINI_API_KEY=...
   OPENROUTER_API_KEY=...
   GROK_API_KEY=...
   TELEGRAM_PROXY=...       # optional
   ```

3. **Set up the database:**
   Run `telegram_news_bot/schema.sql` against your Supabase project.

4. **Sync keywords:**
   ```bash
   python scripts/sync_keywords.py
   ```

## Usage

### Run the pipeline manually
```bash
python run.py --run-now
```

### Start the dashboard
```bash
streamlit run telegram_news_bot/dashboard/app.py --server.port 8501
```

### Start the scheduler (runs pipeline every hour)
```bash
python run.py
```

### Start the API server
```bash
python run.py --api
```

## Dashboard Pages

- **Overview** — Pipeline status, recent articles, real-time logs
- **Articles** — Browse, filter, and export all articles with status tracking
- **Post History** — Dispatch logs with date range and status filters
- **Sources** — Manage RSS feed sources
- **Channels** — Manage Telegram channels and their category routing
- **Categories** — Review keyword-to-category mappings

## Tech Stack

- **Runtime:** Python 3.10+
- **Database:** Supabase (PostgreSQL)
- **Scraping:** feedparser, requests, BeautifulSoup
- **AI:** Google Gemini, OpenRouter (GPT-4o-mini), xAI Grok
- **Dashboard:** Streamlit
- **API:** FastAPI
- **Scheduler:** APScheduler
- **Telegram:** python-telegram-bot
