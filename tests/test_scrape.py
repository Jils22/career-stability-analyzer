import pytest

from src.scrape import _extract_profile_payload


def test_extract_profile_payload_uses_success_items() -> None:
    items = [
        {"status": "success", "full_name": "Ada Lovelace", "headline": "Engineer"},
        {"status": "error", "error": "boom"},
    ]

    assert _extract_profile_payload(items) == {"full_name": "Ada Lovelace", "headline": "Engineer"}


def test_extract_profile_payload_rejects_failed_statuses() -> None:
    items = [
        {"status": "not_found", "url": "https://www.linkedin.com/in/example"},
    ]

    with pytest.raises(RuntimeError, match="not_found"):
        _extract_profile_payload(items)
