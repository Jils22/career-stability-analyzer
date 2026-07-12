import argparse
import csv
import json
import time
from datetime import datetime
from pathlib import Path
from typing import Any

from src.config import CONFIG
from src.db import get_connection, get_saved_profile, save_raw_profile


def _extract_profile_payload(items: list[dict[str, Any]]) -> dict[str, Any]:
    if not items:
        raise RuntimeError("Apify returned no profile items")
    first_item = items[0]
    status = (first_item.get("status") or "").lower()
    if status in {"not_found", "error"}:
        raise RuntimeError(f"Apify reported profile status: {status}")
    if status != "success" and not first_item.get("full_name") and not first_item.get("headline"):
        raise RuntimeError(f"Apify returned unexpected profile payload: {first_item}")
    return {key: value for key, value in first_item.items() if key != "status"}


def load_profiles(batch_size: int = 5) -> list[dict[str, Any]]:
    csv_path = Path(__file__).resolve().parent.parent / "data" / "sample_5_profiles.csv"
    with csv_path.open(newline="", encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))
    return rows[:batch_size]


def _call_apify(linkedin_url: str) -> dict[str, Any]:
    from apify_client import ApifyClient

    client = ApifyClient(CONFIG.APIFY_API_TOKEN)
    run_input = {"profileUrls": [linkedin_url]}
    run = client.actor(CONFIG.APIFY_ACTOR_ID).call(run_input=run_input)
    dataset_id = run.default_dataset_id
    items = list(client.dataset(dataset_id).iterate_items())
    return {"run": run, "items": items}


def scrape_candidate(conn, profile: dict[str, Any], dry_run: bool = False) -> dict[str, Any] | None:
    profile_id = profile.get("id")
    full_name = profile.get("full_name") or "Unknown"
    linkedin_url = profile.get("linkedin_url") or ""
    existing = get_saved_profile(conn, profile_id)
    if existing and existing["scrape_status"] == "success":
        raw_json = json.loads(existing["raw_json"] or "{}") if existing["raw_json"] else {}
        return {"raw_json": raw_json, "status": "cached"}

    if dry_run:
        print(f"[dry-run] would scrape {full_name} -> {linkedin_url}")
        return {"status": "dry_run"}

    try:
        if not CONFIG.APIFY_API_TOKEN or not CONFIG.APIFY_ACTOR_ID:
            raise RuntimeError("APIFY_API_TOKEN and APIFY_ACTOR_ID must be configured")
        response = _call_apify(linkedin_url)
        payload_items = response.get("items") or []
        raw_json = _extract_profile_payload(payload_items)
        save_raw_profile(conn, profile_id, full_name, linkedin_url, raw_json, "success", datetime.utcnow().isoformat())
        conn.commit()
        time.sleep(2.5)
        return {"raw_json": raw_json, "status": "success"}
    except Exception as exc:
        save_raw_profile(conn, profile_id, full_name, linkedin_url, None, "failed", datetime.utcnow().isoformat(), error_message=str(exc))
        conn.commit()
        print(f"[warn] scrape failed for {full_name}: {exc}")
        return {"status": "failed", "error": str(exc)}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    conn = get_connection()
    try:
        profiles = load_profiles(batch_size=CONFIG.DEFAULT_BATCH_SIZE)
        for profile in profiles:
            scrape_candidate(conn, profile, dry_run=args.dry_run)
    finally:
        conn.close()


if __name__ == "__main__":
    main()
