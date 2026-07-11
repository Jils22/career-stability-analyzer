import sys
import types

from src.explain import generate_explanation


def test_generate_explanation_uses_gemini_when_available(monkeypatch):
    class FakeResponse:
        def __init__(self, text):
            self.text = text

    class FakeModel:
        def generate_content(self, prompt):
            return FakeResponse('{"explanation": "Gemini explanation", "flags": "none"}')

    fake_module = types.SimpleNamespace(
        configure=lambda api_key: None,
        GenerativeModel=lambda model_name: FakeModel(),
    )
    monkeypatch.setitem(sys.modules, "google.generativeai", fake_module)

    explanation, flags = generate_explanation(
        {"avg_tenure_years": 1.2, "num_companies": 2, "promotion_count": 1, "shortest_tenure_years": 0.8, "jobs_under_12mo": 1},
        "Moderate Switcher",
        "Jane Doe",
    )

    assert explanation == "Gemini explanation"
    assert flags == "none"
