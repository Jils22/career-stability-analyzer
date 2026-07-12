from __future__ import annotations

from datetime import date, datetime, timedelta
from typing import Any

import pandas as pd
from dateutil.relativedelta import relativedelta


def _coerce_date(value: Any, precision: str | None = None) -> date | None:
    if value in (None, "", "Present", "present"):
        return None
    if isinstance(value, date):
        return value
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, str):
        text = value.strip()
        if not text:
            return None
        if text.lower() == "present":
            return None
        if len(text) == 4 and text.isdigit():
            if precision is None:
                precision = "year_only"
            year = int(text)
            return date(year, 6, 1)
        try:
            return datetime.strptime(text, "%Y-%m-%d").date()
        except ValueError:
            try:
                return datetime.strptime(text, "%Y-%m").date()
            except ValueError:
                try:
                    return datetime.strptime(text, "%Y").date()
                except ValueError:
                    return None
    return None


def _normalize_experience_rows(experiences: list[dict[str, Any]]) -> list[dict[str, Any]]:
    normalized = []
    for item in experiences:
        start_date = _coerce_date(item.get("start_date"), item.get("date_precision"))
        end_date = _coerce_date(item.get("end_date"), item.get("date_precision"))
        if start_date is None and (item.get("date_precision") or "") == "missing":
            start_date = date.today() - timedelta(days=183)
        normalized.append(
            {
                "company": (item.get("company") or "").strip(),
                "title": (item.get("title") or "").strip(),
                "start_date": start_date,
                "end_date": end_date,
                "date_precision": item.get("date_precision") or "full",
            }
        )
    return normalized


def _tenure_years(start_date: date, end_date: date | None) -> float:
    if end_date is None:
        end_date = date.today()
    if end_date < start_date:
        return 0.0
    delta = relativedelta(end_date, start_date)
    years = delta.years + delta.months / 12.0 + delta.days / 365.0
    return max(years, 0.0)


def compute_features(experiences: list[dict[str, Any]]) -> dict[str, Any]:
    normalized = _normalize_experience_rows(experiences)
    if not normalized:
        return {
            "total_experience_years": 0.0,
            "num_companies": 0,
            "avg_tenure_years": 0.0,
            "median_tenure_years": 0.0,
            "shortest_tenure_years": 0.0,
            "jobs_under_12mo": 0,
            "promotion_count": 0,
        }

    # Preserve roles that have no start date so they still count toward company totals,
    # but exclude them from tenure math because their duration is not verifiable.
    dated_rows = [row for row in normalized if row["start_date"] is not None]
    if not dated_rows:
        return {
            "total_experience_years": 0.0,
            "num_companies": len({(item.get("company") or "").strip().lower() for item in normalized}),
            "avg_tenure_years": 0.0,
            "median_tenure_years": 0.0,
            "shortest_tenure_years": 0.0,
            "jobs_under_12mo": 0,
            "promotion_count": 0,
        }

    rows = []
    tenures = []
    for item in normalized:
        tenure_years = _tenure_years(item["start_date"], item["end_date"]) if item["start_date"] is not None else 0.0
        rows.append(
            {
                "company": item["company"],
                "title": item["title"],
                "start_date": item["start_date"],
                "end_date": item["end_date"],
                "tenure_years": tenure_years,
            }
        )
        if item["start_date"] is not None:
            tenures.append(tenure_years)

    df = pd.DataFrame(rows)
    if df.empty:
        return {
            "total_experience_years": 0.0,
            "num_companies": 0,
            "avg_tenure_years": 0.0,
            "median_tenure_years": 0.0,
            "shortest_tenure_years": 0.0,
            "jobs_under_12mo": 0,
            "promotion_count": 0,
        }

    company_names = [item["company"].lower().strip() for item in normalized]
    promotion_count = 0
    for idx, item in enumerate(normalized[:-1]):
        current_company = item["company"].lower().strip()
        next_company = normalized[idx + 1]["company"].lower().strip()
        current_title = item["title"].strip()
        next_title = normalized[idx + 1]["title"].strip()
        if current_company == next_company and current_title != next_title:
            current_end = item["end_date"] or date.today()
            next_start = normalized[idx + 1]["start_date"]
            if next_start <= (current_end + timedelta(days=60)):
                promotion_count += 1

    unique_companies = {company.lower().strip() for company in company_names}

    return {
        "total_experience_years": sum(tenures),
        "num_companies": len(unique_companies),
        "avg_tenure_years": sum(tenures) / len(tenures),
        "median_tenure_years": float(pd.Series(tenures).median()),
        "shortest_tenure_years": min(tenures),
        "jobs_under_12mo": int(sum(1 for value in tenures if value < 1.0)),
        "promotion_count": promotion_count,
    }
