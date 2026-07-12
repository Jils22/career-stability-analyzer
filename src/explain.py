import json
import os
from typing import Any

from src.config import CONFIG


def generate_explanation(features: dict[str, Any], category: str, candidate_name: str | None = None) -> tuple[str, str | None]:
    try:
        from google import genai as google_genai  # type: ignore
    except Exception:
        google_genai = None

    if google_genai is None or not CONFIG.GOOGLE_API_KEY:
        return _fallback_explanation(features, category, candidate_name), None

    try:
        client = google_genai.Client(api_key=CONFIG.GOOGLE_API_KEY)
        prompt = (
            f"Features: {json.dumps(features, sort_keys=True)}\n"
            f"Assigned category: {category}\n"
            "Write 2-3 sentences explaining the classification. Also include a short flags note about any anomaly worth verifying. "
            "Return JSON with keys 'explanation' and 'flags'."
        )
        response = client.models.generate_content(model=CONFIG.GEMINI_MODEL, contents=prompt)
        text = response.text if getattr(response, "text", None) else ""
        parsed = json.loads(text)
        explanation = parsed.get("explanation") or _fallback_explanation(features, category, candidate_name)
        flags = parsed.get("flags")
        return str(explanation), str(flags) if flags else None
    except Exception:
        return _fallback_explanation(features, category, candidate_name), None


def _fallback_explanation(features: dict[str, Any], category: str, candidate_name: str | None = None) -> str:
    name = candidate_name or "this candidate"
    avg_tenure = float(features.get("avg_tenure_years", 0.0))
    companies = int(features.get("num_companies", 0))
    promotions = int(features.get("promotion_count", 0))
    shortest = float(features.get("shortest_tenure_years", 0.0))
    jobs_under_12mo = int(features.get("jobs_under_12mo", 0))
    return (
        f"{name} is classified as {category} because the profile shows an average tenure of {avg_tenure:.1f} years across {companies} companies, "
        f"with {promotions} promotion signal(s) and {jobs_under_12mo} role(s) lasting under 12 months. "
        f"The shortest stay of {shortest:.1f} years is worth reviewing for contract or transition-related context."
    )
