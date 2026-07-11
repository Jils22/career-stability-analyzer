import json
import re
from datetime import date, datetime
from typing import Any


def _coerce_date(value: Any) -> tuple[date | None, str]:
    if value in (None, "", "Present", "present"):
        return None, "inferred"
    if isinstance(value, date):
        return value, "full"
    if isinstance(value, datetime):
        return value.date(), "full"
    if isinstance(value, str):
        text = value.strip()
        if not text or text.lower() == "present":
            return None, "inferred"
        if re.fullmatch(r"\d{4}", text):
            return date(int(text), 6, 1), "year_only"
        if re.fullmatch(r"\d{4}-\d{2}", text):
            try:
                return datetime.strptime(text, "%Y-%m").date(), "month_year"
            except ValueError:
                return None, "inferred"
        if re.fullmatch(r"\d{4}-\d{2}-\d{2}", text):
            try:
                return datetime.strptime(text, "%Y-%m-%d").date(), "full"
            except ValueError:
                return None, "inferred"
        if "T" in text:
            try:
                return datetime.fromisoformat(text.replace("Z", "+00:00")).date(), "full"
            except ValueError:
                return None, "inferred"
        return None, "inferred"
    return None, "inferred"


def _extract_experience_candidates(raw_json: Any) -> list[dict[str, Any]]:
    if isinstance(raw_json, list):
        return [item for item in raw_json if isinstance(item, dict)]
    if isinstance(raw_json, dict):
        for key in ("experiences", "employment_history", "positions", "experience", "jobs"):
            value = raw_json.get(key)
            if isinstance(value, list):
                return [item for item in value if isinstance(item, dict)]
        for value in raw_json.values():
            if isinstance(value, (dict, list)):
                nested = _extract_experience_candidates(value)
                if nested:
                    return nested
    return []


def standardize_profile(raw_json: Any) -> list[dict[str, Any]]:
    candidates = _extract_experience_candidates(raw_json)
    standardized = []
    for item in candidates:
        company = None
        title = None
        start_date = None
        end_date = None
        date_precision = "inferred"

        for key in ("company", "employer", "organization", "company_name"):
            value = item.get(key)
            if isinstance(value, str) and value.strip():
                company = value.strip()
                break
        for key in ("title", "role", "position", "job_title"):
            value = item.get(key)
            if isinstance(value, str) and value.strip():
                title = value.strip()
                break

        for key in ("start_date", "started_at", "start", "from"):
            value = item.get(key)
            if value is not None:
                parsed, precision = _coerce_date(value)
                start_date = parsed
                date_precision = precision
                break
        for key in ("end_date", "ended_at", "end", "to"):
            value = item.get(key)
            if value is not None:
                parsed, precision = _coerce_date(value)
                end_date = parsed
                if precision != "inferred":
                    date_precision = precision
                break
        if company and title and start_date:
            standardized.append(
                {
                    "company": company,
                    "title": title,
                    "start_date": start_date.strftime("%Y-%m-%d") if start_date else None,
                    "end_date": end_date.strftime("%Y-%m-%d") if end_date else None,
                    "date_precision": date_precision,
                }
            )
    return standardized
