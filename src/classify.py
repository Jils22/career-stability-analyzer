from src.config import CONFIG


def classify(features: dict) -> str:
    avg_tenure = float(features.get("avg_tenure_years", 0.0))
    jobs_under_12mo = int(features.get("jobs_under_12mo", 0))

    if avg_tenure < CONFIG.IMMEDIATE_SWITCHER_MAX_AVG_TENURE and jobs_under_12mo >= 2:
        return "Immediate/Frequent Switcher"
    if avg_tenure <= CONFIG.MODERATE_SWITCHER_MAX_AVG_TENURE:
        return "Moderate Switcher"
    return "Slow/Stable Switcher"
