from src.pipeline import run_pipeline


if __name__ == "__main__":
    results = run_pipeline(batch_size=5)
    print("\nSummary")
    print("-" * 80)
    for item in results:
        print(f"{item['name']:<25} {item['category']:<24} avg_tenure={item['avg_tenure_years']:.2f} explanation={item['explanation']}")
