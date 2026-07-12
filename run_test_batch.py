import sys

from src.pipeline import run_pipeline


if __name__ == "__main__":
    live = "--live" in sys.argv
    if live:
        print("⚠️  LIVE MODE — this will call the real Apify and Gemini APIs and use real credits/quota")
    results = run_pipeline(batch_size=5, dry_run=not live)
    print("\nSummary")
    print("-" * 100)
    for item in results:
        avg_tenure = "n/a" if item.get("avg_tenure_years") is None else f"{item['avg_tenure_years']:.2f}"
        print(f"{item['name']:<25} {item['category']:<24} avg_tenure={avg_tenure:<6} explanation={item['explanation']}")
