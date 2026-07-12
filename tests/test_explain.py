import sys
import types

from src.explain import generate_explanation


def test_generate_explanation_uses_gemini_when_available(monkeypatch):
    class FakeResponse:
        def __init__(self, text):
            self.text = text

    class FakeClient:
        class Models:
            def generate_content(self, model, contents):
                return FakeResponse('{"explanation": "Gemini explanation", "flags": "none"}')

        def __init__(self, api_key):
            self.models = self.Models()

    fake_module = types.SimpleNamespace(Client=lambda api_key: FakeClient(api_key))
    monkeypatch.setitem(sys.modules, "google", types.SimpleNamespace(genai=fake_module))

    explanation, flags = generate_explanation(
        {"avg_tenure_years": 1.2, "num_companies": 2, "promotion_count": 1, "shortest_tenure_years": 0.8, "jobs_under_12mo": 1},
        "Moderate Switcher",
        "Jane Doe",
    )

    assert explanation == "Gemini explanation"
    assert flags == "none"
