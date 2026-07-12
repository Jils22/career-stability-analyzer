# Career Stability Analyzer

A Python MVP that processes LinkedIn profile URLs, classifies candidates into career-switching buckets, and exposes the results through a simple FastAPI app.

## Features
- Reads a small batch of profiles from CSV
- Scrapes profile data via Apify when credentials are available
- Standardizes experience history
- Computes career stability features
- Classifies candidates as:
  - Immediate/Frequent Switcher
  - Moderate Switcher
  - Slow/Stable Switcher
- Generates explanation text with Gemini
- Exposes results via FastAPI

## Project structure
- [src/config.py](src/config.py) — configuration and environment loading
- [src/db.py](src/db.py) — SQLite persistence
- [src/scrape.py](src/scrape.py) — scraping entrypoint
- [src/standardize.py](src/standardize.py) — normalization logic
- [src/features.py](src/features.py) — feature engineering
- [src/classify.py](src/classify.py) — deterministic classification
- [src/explain.py](src/explain.py) — explanation generation
- [src/pipeline.py](src/pipeline.py) — orchestration
- [src/api.py](src/api.py) — FastAPI app

## Setup
1. Create and activate a virtual environment
   ```bash
   py -3 -m venv venv
   .\venv\Scripts\activate
   ```
2. Install dependencies
   ```bash
   pip install -r requirements.txt
   ```
3. Copy the environment template
   ```bash
   copy .env.example .env
   ```
4. Fill in your real values in `.env` for Apify and Google AI Studio/Gemini if you want live scrapes/explanations.

## Run tests
```bash
py -3 -m pytest -q
```

## Run the batch pipeline
```bash
py -3 run_test_batch.py
```

## Run the API
```bash
py -3 -m uvicorn src.api:app --reload
```

Then open:
- http://127.0.0.1:8000/candidates
- http://127.0.0.1:8000/docs

## Deployment
- Build command: `pip install -r requirements.txt`
- Start command: `uvicorn src.api:app --host 0.0.0.0 --port $PORT`
- Required environment variables in Render:
  - `APIFY_API_TOKEN`
  - `APIFY_ACTOR_ID`
  - `GOOGLE_API_KEY`
  - `GEMINI_MODEL`
  - `DATABASE_URL`
  - `BATCH_SIZE`
  - `MAX_ALLOWED_BATCH_SIZE`

## Notes
- The current sample run uses a fallback path when live API credentials are not present.
- For real LinkedIn scrapes and richer explanations, provide valid Apify and Gemini credentials.
