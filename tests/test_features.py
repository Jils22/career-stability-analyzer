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
