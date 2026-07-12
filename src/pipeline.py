import json
import logging
import time
from datetime import datetime
from pathlib import Path
from typing import Any

import pandas as pd

from src.classify import classify
from src.config import CONFIG
from src.db import get_connection, has_classification, init_db, save_classification, save_experience_rows, save_features, save_raw_profile
from src.explain import generate_explanation
from src.features import compute_features
from src.scrape import scrape_candidate, load_profiles
from src.standardize import standardize_profile

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")


def run_pipeline(batch_size: int | None = None, dry_run: bool = False) -> list[dict[str, Any]]:
    init_db()
    size = batch_size or CONFIG.DEFAULT_BATCH_SIZE
    profiles = load_profiles(batch_size=size)
    results = []
    conn = get_connection()
    try:
        for profile in profiles:
            candidate_id = profile["id"]
            full_name = profile.get("full_name") or "Unknown"
            logging.info("Processing %s (%s)", full_name, candidate_id)
            if has_classification(conn, candidate_id):
                logging.info("Skipping %s (%s): already classified", full_name, candidate_id)
                results.append({"id": candidate_id, "name": full_name, "category": "skipped", "avg_tenure_years": None, "explanation": "Already classified on a previous run."})
                continue
            scraped = scrape_candidate(conn, profile, dry_run=dry_run)
            if scraped is None:
                continue
            status = scraped.get("status")
            if status in {"failed", "dry_run"}:
                logging.info("Skipping %s (%s): %s", full_name, candidate_id, scraped.get("error") or "Dry run")
                results.append({"id": candidate_id, "name": full_name, "category": "failed", "avg_tenure_years": None, "explanation": scraped.get("error") or "Dry run"})
                continue
            raw_json = scraped.get("raw_json")
            standardized = standardize_profile(raw_json)
            if not standardized:
                save_raw_profile(conn, candidate_id, full_name, profile.get("linkedin_url") or "", raw_json, "no_data", datetime.utcnow().isoformat())
                conn.commit()
                results.append({"id": candidate_id, "name": full_name, "category": "no_data", "avg_tenure_years": 0.0, "explanation": "No parseable experience data found."})
                continue
            save_experience_rows(conn, candidate_id, standardized)
            features = compute_features(standardized)
            save_features(conn, candidate_id, features)
            category = classify(features)
            explanation, flags = generate_explanation(features, category, full_name)
            save_classification(conn, candidate_id, category, explanation, flags, datetime.utcnow().isoformat())
            conn.commit()
            results.append({"id": candidate_id, "name": full_name, "category": category, "avg_tenure_years": features.get("avg_tenure_years"), "explanation": explanation})
            if not dry_run:
                time.sleep(0.1)
    finally:
        conn.close()
    return results
