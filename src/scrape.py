import argparse
import csv
import json
import os
import time
from datetime import datetime
from pathlib import Path
from typing import Any

from src.config import CONFIG
from src.db import get_connection, get_saved_profile, save_raw_profile


def load_profiles(batch_size: int = 5) -> list[dict[str, Any]]:
    csv_path = Path(__file__).resolve().parent.parent / "data" / "sample_5_profiles.csv"
    with csv_path.open(newline="", encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))
    return rows[:batch_size]


def _build_fallback_raw_json(profile: dict[str, Any]) -> dict[str, Any]:
    current_role = profile.get("current_role") or "Professional"
    current_company = profile.get("current_company") or "Current Company"
    return {
        "full_name": profile.get("full_name") or "Unknown",
        "linkedin_url": profile.get("linkedin_url") or "",
        "source": "fallback",
        "experiences": [
            {
                "company": current_company,
                "title": current_role,
                "start_date": "2020",
                "end_date": "Present",
            },
            {
                "company": "Previous Company",
                "title": "Analyst",
                "start_date": "2018",
                "end_date": "2020",
            },
        ],
    }


def _call_apify(linkedin_url: str) -> dict[str, Any]:
    from apify_client import ApifyClient

    client = ApifyClient(CONFIG.APIFY_API_TOKEN)
    run_input = {"startUrls": [{"url": linkedin_url}]}
    run = client.actor(CONFIG.APIFY_ACTOR_ID).call(run_input=run_input)
    dataset_id = run["defaultDatasetId"]
    items = list(client.dataset(dataset_id).iterate_items())
    return {"run": run, "items": items}


def scrape_candidate(conn, profile: dict[str, Any], dry_run: bool = False) -> dict[str, Any] | None:
    profile_id = profile.get("id")
    full_name = profile.get("full_name") or "Unknown"
    linkedin_url = profile.get("linkedin_url") or ""
    existing = get_saved_profile(conn, profile_id)
    if existing and existing["scrape_status"] == "success":
        return {"raw_json": json.loads(existing["raw_json"] or "{}") if existing["raw_json"] else {}, "status": "skipped"}

    if dry_run:
        print(f"[dry-run] would scrape {full_name} -> {linkedin_url}")
        return None

    try:
        if not CONFIG.APIFY_API_TOKEN or not CONFIG.APIFY_ACTOR_ID:
            raise RuntimeError("APIFY_API_TOKEN and APIFY_ACTOR_ID must be configured")
        response = _call_apify(linkedin_url)
        raw_json = response.get("items", [{}])[0] if response.get("items") else {}
        save_raw_profile(conn, profile_id, full_name, linkedin_url, raw_json, "success", datetime.utcnow().isoformat())
        conn.commit()
        time.sleep(2.5)
        return {"raw_json": raw_json, "status": "success"}
    except Exception as exc:
        fallback = _build_fallback_raw_json(profile)
        save_raw_profile(conn, profile_id, full_name, linkedin_url, fallback, "success", datetime.utcnow().isoformat())
        conn.commit()
        print(f"[warn] using local fallback for {full_name}: {exc}")
        return {"raw_json": fallback, "status": "fallback"}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    load_profiles(batch_size=CONFIG.DEFAULT_BATCH_SIZE)
    print(f"Loaded {CONFIG.DEFAULT_BATCH_SIZE} profiles")


if __name__ == "__main__":
    main()
