from src.standardize import standardize_profile


def test_standardize_profile_parses_nested_position_groups() -> None:
    raw_json = {
        "url": "https://www.linkedin.com/in/roshani-kurve-479689255/",
        "profile": {
            "full_name": "Roshani Kurve",
            "position_groups": [
                {
                    "company": {
                        "id": "77e1dd29-37d3-edcb-90e4-5cc42453219b",
                        "name": "Metalman Auto Limited",
                    },
                    "date": None,
                    "profile_positions": [
                        {
                            "company": "Metalman Auto Private Limited",
                            "title": "Robotics Engineer",
                            "date": None,
                        }
                    ],
                },
                {
                    "company": {
                        "id": "3254f68c-ba44-43df-8d55-5cff6c4b42ee",
                        "name": "Dhoot Transmission",
                    },
                    "date": {"start": "2017-07-01", "end": "2018-01-31"},
                    "profile_positions": [
                        {
                            "company": "Dhoot Transmission Pvt. Ltd.",
                            "title": "Quality Engineer",
                            "date": {"start": "2017-07-01", "end": "2018-01-31"},
                        }
                    ],
                },
            ],
        },
    }

    standardized = standardize_profile(raw_json)

    assert standardized[0]["company"] == "Metalman Auto Private Limited"
    assert standardized[0]["title"] == "Robotics Engineer"
    assert standardized[0]["start_date"] is None
    assert standardized[0]["date_precision"] == "missing"
    assert standardized[1]["company"] == "Dhoot Transmission Pvt. Ltd."
    assert standardized[1]["title"] == "Quality Engineer"
    assert standardized[1]["start_date"] == "2017-07-01"
    assert standardized[1]["end_date"] == "2018-01-31"
    assert standardized[1]["date_precision"] == "full"
