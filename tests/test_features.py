from src.classify import classify
from src.features import compute_features


def test_three_jobs_with_known_tenures():
    experiences = [
        {"company": "A", "title": "Engineer", "start_date": "2022-01-01", "end_date": "2022-07-01"},
        {"company": "B", "title": "Engineer", "start_date": "2022-08-01", "end_date": "2024-02-01"},
        {"company": "C", "title": "Engineer", "start_date": "2024-03-01", "end_date": "2027-03-01"},
    ]

    features = compute_features(experiences)

    assert features["num_companies"] == 3
    assert features["avg_tenure_years"] == 1.6666666666666667
    assert features["median_tenure_years"] == 1.5
    assert features["shortest_tenure_years"] == 0.5
    assert features["jobs_under_12mo"] == 1


def test_same_company_promotion_is_not_company_switch():
    experiences = [
        {"company": "Acme", "title": "Analyst", "start_date": "2021-01-01", "end_date": "2022-01-01"},
        {"company": "Acme", "title": "Senior Analyst", "start_date": "2022-02-01", "end_date": "2023-01-01"},
    ]

    features = compute_features(experiences)

    assert features["num_companies"] == 1
    assert features["promotion_count"] == 1


def test_inferred_end_date_and_year_only_precision_are_handled():
    experiences = [
        {"company": "X", "title": "Intern", "start_date": "2020", "end_date": "2021", "date_precision": "year_only"},
        {"company": "Y", "title": "Engineer", "start_date": "2021", "end_date": "2023", "date_precision": "year_only"},
    ]

    features = compute_features(experiences)

    assert features["num_companies"] == 2
    assert features["avg_tenure_years"] == 1.5
    assert features["median_tenure_years"] == 1.5


def test_short_history_with_undated_role_is_not_treated_as_moderate_switcher():
    features = {"avg_tenure_years": 0.58, "jobs_under_12mo": 0, "num_companies": 2}

    assert classify(features) == "Insufficient History"


def test_kishan_shah_single_short_job_is_insufficient_history():
    # Regression: real production features for Kishan Shah (Neon DB, live Apify run).
    features = {
        "total_experience_years": 0.5054794520547945,
        "num_companies": 1,
        "avg_tenure_years": 0.5054794520547945,
        "median_tenure_years": 0.5054794520547945,
        "shortest_tenure_years": 0.5054794520547945,
        "jobs_under_12mo": 1,
        "promotion_count": 0,
    }

    assert classify(features) == "Insufficient History"


def test_short_undated_history_is_flagged_as_insufficient_history():
    features = {"avg_tenure_years": 0.58, "jobs_under_12mo": 1, "num_companies": 2}

    assert classify(features) == "Insufficient History"
