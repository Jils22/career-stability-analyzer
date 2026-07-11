from typing import Any

from fastapi import FastAPI, HTTPException

from src.config import CONFIG
from src.db import fetch_all_processed_candidates, get_connection
from src.pipeline import run_pipeline

app = FastAPI(title="Career Stability Analyzer")


@app.get("/candidates")
def list_candidates() -> list[dict[str, Any]]:
    conn = get_connection()
    try:
        rows = fetch_all_processed_candidates(conn)
        return [
            {
                "id": row["id"],
                "full_name": row["full_name"],
                "category": row["category"],
                "explanation": row["explanation"],
                "avg_tenure_years": row["avg_tenure_years"],
            }
            for row in rows
        ]
    finally:
        conn.close()


@app.get("/candidates/{candidate_id}")
def get_candidate(candidate_id: str) -> dict[str, Any]:
    conn = get_connection()
    try:
        row = conn.execute(
            """
            SELECT r.id, r.full_name, c.category, c.explanation, c.flags, f.*
            FROM raw_profiles r
            LEFT JOIN classification_results c ON c.candidate_id = r.id
            LEFT JOIN career_features f ON f.candidate_id = r.id
            WHERE r.id = ?
            """,
            (candidate_id,),
        ).fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail="Candidate not found")
        return dict(row)
    finally:
        conn.close()


@app.post("/pipeline/run")
def run_batch(batch_size: int | None = None) -> dict[str, Any]:
    size = batch_size or CONFIG.DEFAULT_BATCH_SIZE
    if size > CONFIG.MAX_ALLOWED_BATCH_SIZE:
        raise HTTPException(status_code=400, detail="Batch size exceeds configured maximum")
    results = run_pipeline(batch_size=size)
    return {"status": "ok", "processed": len(results), "results": results}
