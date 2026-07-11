# Career Stability Analyzer — Build Spec (MVP, 5-profile test batch)

## 0. Goal

Build a pipeline that takes LinkedIn profile URLs, scrapes them via **Apify** (already-owned actor/account), extracts employment history, computes career-stability features, classifies the candidate into one of three buckets, and generates an AI explanation for the classification.

**This run is scoped to exactly 5 profiles** (in `data/sample_5_profiles.csv`) to conserve Apify free-tier credits. Everything must work end-to-end on 5 before we scale to the full 1,000-row batch. Do not build anything that assumes unlimited scrape calls — batch size must be a config value, defaulting to 5.

## 1. Classification categories

- **Immediate/Frequent Switcher** — avg tenure < 1.0 yr AND ≥2 jobs under 12 months
- **Moderate Switcher** — avg tenure 1.0–2.0 yrs
- **Slow/Stable Switcher** — avg tenure > 2.0 yrs

These thresholds live in a single config file/constants module — not hardcoded inline — so they can be tuned after we eyeball results.

## 2. Tech stack

- **Language:** Python 3.11+
- **Scraping:** Apify Python client (`apify-client`), calling an existing LinkedIn profile actor via API token (not the actor build itself — assume actor already exists/works from prior project)
- **Database:** PostgreSQL (reuse existing DB from prior LinkedIn-repair project if available; otherwise SQLite is fine for this 5-profile test to avoid setup overhead — make this swappable via a `DATABASE_URL` env var)
- **Data processing:** pandas, python-dateutil
- **AI explanation:** Anthropic API (`anthropic` Python SDK), model `claude-sonnet-4-6`
- **API layer:** FastAPI + uvicorn
- **Env management:** python-dotenv, `.env` file (never commit secrets)

## 3. Folder structure

```
career-stability-analyzer/
├── .env.example
├── requirements.txt
├── README.md
├── data/
│   └── sample_5_profiles.csv          # input, already provided
├── src/
│   ├── config.py                      # thresholds, batch size, env loading
│   ├── db.py                          # DB connection + table creation
│   ├── scrape.py                      # Apify call, raw profile ingestion
│   ├── standardize.py                 # raw JSON -> clean experience schema
│   ├── features.py                    # pandas feature engineering
│   ├── classify.py                    # rule-based classifier
│   ├── explain.py                     # Anthropic API call for explanation
│   ├── pipeline.py                    # orchestrates scrape->standardize->feature->classify->explain
│   └── api.py                         # FastAPI app exposing results
├── tests/
│   └── test_features.py               # unit tests against hand-computed expected values
└── run_test_batch.py                  # entrypoint: runs the 5-profile batch end to end
```

## 4. Data models

### 4.1 Raw scrape storage — table `raw_profiles`
| column | type | notes |
|---|---|---|
| id | uuid (from CSV) | primary key |
| full_name | text | |
| linkedin_url | text | |
| raw_json | jsonb / text | full unmodified Apify actor output |
| scrape_status | text | `pending`, `success`, `failed`, `no_data` |
| scraped_at | timestamp | |

### 4.2 Standardized experience — table `experience`
| column | type | notes |
|---|---|---|
| candidate_id | uuid | FK to raw_profiles.id |
| company | text | |
| title | text | |
| start_date | date | normalized to YYYY-MM-01; if only year given, default month=06 and flag `date_precision='year_only'` |
| end_date | date | nullable; null = "Present", compute tenure to today's date |
| date_precision | text | `full`, `month_year`, `year_only`, `inferred` |

### 4.3 Computed features — table `career_features`
| column | type |
|---|---|
| candidate_id | uuid |
| total_experience_years | float |
| num_companies | int |
| avg_tenure_years | float |
| median_tenure_years | float |
| shortest_tenure_years | float |
| jobs_under_12mo | int |
| promotion_count | int |

### 4.4 Classification result — table `classification_results`
| column | type |
|---|---|
| candidate_id | uuid |
| category | text | one of the 3 labels |
| explanation | text | AI-generated |
| flags | text | AI-flagged anomalies (layoff/overlap/contract suspicion), nullable |
| classified_at | timestamp |

## 5. Module-by-module behavior

### `src/scrape.py`
- Reads `data/sample_5_profiles.csv`, takes `BATCH_SIZE` (default 5, from config) rows.
- For each `linkedin_url`, calls the Apify actor via `apify-client`, using `APIFY_API_TOKEN` env var and `APIFY_ACTOR_ID` env var (both placeholders in `.env.example` — user fills in their own).
- Writes raw actor output to `raw_profiles.raw_json`, sets `scrape_status`.
- **Must be idempotent**: if a row already has `scrape_status='success'`, skip re-scraping it (checkpoint/resume logic, same pattern as the prior candidate-repair project).
- Include a `--dry-run` flag that prints what would be scraped without calling Apify, for safety when testing the script itself.
- Rate-limit: sleep 2–3 seconds between calls, log estimated credit cost if the actor response includes usage info.

### `src/standardize.py`
- Parses whatever fields the Apify actor returns for experience/employment history into the `experience` table schema.
- Handle "Present"/ongoing roles → `end_date = NULL`.
- Handle missing months → `date_precision` flag as described above.
- Handle same-company consecutive entries with different titles → this is a promotion, not a company switch (used later in `promotion_count`).
- Log (don't crash) on any profile with zero parseable experience entries — write `scrape_status='no_data'` equivalent flag and move on; must not halt the batch.

### `src/features.py`
- Pure pandas/dateutil, no AI calls.
- Given a candidate's rows from `experience`, compute all 7 fields in `career_features` table (4.3).
- Promotion detection rule: same `company` (case-insensitive, trimmed), different `title`, and date ranges are contiguous or overlapping.
- Unit-testable: write at least 3 test cases in `tests/test_features.py` using hand-constructed experience lists with known expected output (e.g., a candidate with 3 jobs of exactly 6mo/18mo/36mo should produce a specific avg/median).

### `src/classify.py`
- Pure function: takes a `career_features` row, returns category string per thresholds in `config.py`.
- No AI, no randomness — must be deterministic and same output every run for same input.

### `src/explain.py`
- Calls Anthropic API (`claude-sonnet-4-6`), passing ONLY the computed features (never raw scraped profile text) plus the classification result.
- Prompt template (paraphrase, don't hardcode exactly — adapt as needed):
  - Input: avg tenure, num companies, promotions, shortest tenure, jobs_under_12mo, assigned category.
  - Ask for: 2–3 sentence recruiter-friendly explanation, plus a separate short note on any anomaly worth flagging (e.g. "shortest stay of 4 months could indicate a layoff or contract role — verify with candidate").
  - Output must be parsed into `explanation` and `flags` fields separately (structured JSON response from the model — instruct it to return only JSON, no preamble).
- Handle API errors gracefully (retry once, then log failure and continue batch — one failed explanation must not kill the whole batch run).

### `src/pipeline.py`
- Orchestrates: scrape (if not already done) → standardize → features → classify → explain → write to `classification_results`.
- Should be runnable per-candidate or as a full batch.
- Log progress per candidate (name, status) to stdout so batch runs are observable.

### `src/api.py`
- FastAPI app with:
  - `GET /candidates` — list all processed candidates with category + summary
  - `GET /candidates/{id}` — full detail: features + classification + explanation + flags
  - `POST /pipeline/run` — triggers pipeline run for the configured batch (guard this behind a check that batch size ≤ env-configured max, to prevent accidental large runs)

### `run_test_batch.py`
- Single entrypoint script: `python run_test_batch.py`
- Runs the full pipeline against the 5-profile CSV, prints a final summary table (name, category, avg tenure, explanation) to console.
- This is the main thing to run to validate the whole system works before scaling up.

## 6. Environment variables (`.env.example`)

```
APIFY_API_TOKEN=your_apify_token_here
APIFY_ACTOR_ID=your_linkedin_actor_id_here
ANTHROPIC_API_KEY=your_anthropic_key_here
DATABASE_URL=sqlite:///./career_stability.db
BATCH_SIZE=5
MAX_ALLOWED_BATCH_SIZE=5
```

## 7. Acceptance criteria for this test run

- [ ] Running `python run_test_batch.py` processes exactly 5 candidates end to end without manual intervention.
- [ ] Re-running it a second time does NOT re-call Apify for already-scraped candidates (checkpoint works).
- [ ] Console summary table shows all 5 candidates with a category and non-empty explanation.
- [ ] At least one candidate with `date_precision != 'full'` is handled without crashing (expect this given the CSV's `missing_duration_text` issue tag).
- [ ] `tests/test_features.py` passes with hand-verified expected values.
- [ ] No AI call receives raw scraped profile text — only computed numeric/categorical features (verify by checking the exact payload sent to `explain.py`'s API call).
- [ ] Total Apify calls made in a full fresh run = 5, not more (log and count them).

## 8. Explicitly out of scope for this pass

- Full 1,000-row batch run (later, once this validates)
- Dashboard/frontend UI
- Company-tier / industry classification features
- Salary, retention, or offer-acceptance prediction
- Any scraping method other than the existing Apify actor (no direct LinkedIn login libraries, no Selenium against linkedin.com)

## 9. Notes for the build agent

- Prioritize correctness and observability over speed — this is a 5-record test, not a performance-critical system.
- Every external call (Apify, Anthropic) should be wrapped in try/except with clear logging — a single bad profile must never crash the batch.
- Keep `config.py` as the single source of truth for thresholds and batch size so the human operator can tune without touching logic files.
