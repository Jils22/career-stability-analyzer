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
        profile = raw_json.get("profile")
        if isinstance(profile, dict):
            position_groups = profile.get("position_groups")
            if isinstance(position_groups, list):
                candidates = []
                for group in position_groups:
                    if not isinstance(group, dict):
                        continue
                    group_company = group.get("company")
                    group_date = group.get("date")
                    profile_positions = group.get("profile_positions")
                    if not isinstance(profile_positions, list):
                        continue
                    for position in profile_positions:
                        if not isinstance(position, dict):
                            continue
                        candidates.append(
                            {
                                "company": position.get("company"),
                                "title": position.get("title"),
                                "date": position.get("date") if position.get("date") is not None else group_date,
                                "group_company": group_company,
                            }
                        )
                if candidates:
                    return candidates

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


def _normalize_company(value: Any) -> str | None:
    if isinstance(value, str) and value.strip():
        return value.strip()
    if isinstance(value, dict):
        for key in ("name", "company_name", "company"):
            nested_value = value.get(key)
            if isinstance(nested_value, str) and nested_value.strip():
                return nested_value.strip()
    return None


def _parse_position_dates(date_payload: Any) -> tuple[date | None, date | None, str]:
    if date_payload is None:
        return None, None, "missing"
    if isinstance(date_payload, dict):
        start_value = date_payload.get("start")
        end_value = date_payload.get("end")
        start_date, _ = _coerce_date(start_value)
        end_date, _ = _coerce_date(end_value)
        precision = "full"
        if start_date is None and end_date is None:
            return None, None, "missing"
        return start_date, end_date, precision
    parsed, precision = _coerce_date(date_payload)
    return parsed, None, precision


def standardize_profile(raw_json: Any) -> list[dict[str, Any]]:
    candidates = _extract_experience_candidates(raw_json)
    standardized = []
    for item in candidates:
        company = _normalize_company(item.get("company")) or _normalize_company(item.get("group_company"))
        title = None
        for key in ("title", "role", "position", "job_title"):
            value = item.get(key)
            if isinstance(value, str) and value.strip():
                title = value.strip()
                break

        start_date, end_date, date_precision = _parse_position_dates(item.get("date"))

        if company and title:
            # Missing-date roles are preserved so they still count toward company totals,
            # while tenure math is skipped when no start date is available.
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
