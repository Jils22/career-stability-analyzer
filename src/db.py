import json
from pathlib import Path
from typing import Any

from sqlalchemy import create_engine, inspect, text

from src.config import CONFIG


def _get_engine():
    database_url = CONFIG.DATABASE_URL
    if database_url.startswith("sqlite:///./"):
        db_path = (Path(__file__).resolve().parent.parent / database_url.replace("sqlite:///./", "")).resolve()
        database_url = f"sqlite:///{db_path}"
    elif database_url.startswith("sqlite://"):
        db_path = Path(database_url.replace("sqlite://", "")).resolve()
        database_url = f"sqlite:///{db_path}"
    return create_engine(database_url, future=True)


def get_connection():
    return _get_engine().connect()


def init_db() -> None:
    engine = _get_engine()
    with engine.begin() as conn:
        inspector = inspect(engine)
        if not inspector.has_table("raw_profiles"):
            conn.execute(
                text(
                    """
                    CREATE TABLE raw_profiles (
                        id TEXT PRIMARY KEY,
                        full_name TEXT,
                        linkedin_url TEXT,
                        raw_json TEXT,
                        scrape_status TEXT DEFAULT 'pending',
                        scraped_at TEXT,
                        error_message TEXT
                    )
                    """
                )
            )
        else:
            columns = {column["name"] for column in inspector.get_columns("raw_profiles")}
            if "error_message" not in columns:
                conn.execute(text("ALTER TABLE raw_profiles ADD COLUMN error_message TEXT"))

        if not inspector.has_table("experience"):
            conn.execute(
                text(
                    """
                    CREATE TABLE experience (
                        candidate_id TEXT,
                        company TEXT,
                        title TEXT,
                        start_date TEXT,
                        end_date TEXT,
                        date_precision TEXT
                    )
                    """
                )
            )

        if not inspector.has_table("career_features"):
            conn.execute(
                text(
                    """
                    CREATE TABLE career_features (
                        candidate_id TEXT PRIMARY KEY,
                        total_experience_years REAL,
                        num_companies INTEGER,
                        avg_tenure_years REAL,
                        median_tenure_years REAL,
                        shortest_tenure_years REAL,
                        jobs_under_12mo INTEGER,
                        promotion_count INTEGER
                    )
                    """
                )
            )

        if not inspector.has_table("classification_results"):
            conn.execute(
                text(
                    """
                    CREATE TABLE classification_results (
                        candidate_id TEXT PRIMARY KEY,
                        category TEXT,
                        explanation TEXT,
                        flags TEXT,
                        classified_at TEXT
                    )
                    """
                )
            )


def save_raw_profile(conn, profile_id: str, full_name: str, linkedin_url: str, raw_json: dict[str, Any] | None, scrape_status: str, scraped_at: str | None = None, error_message: str | None = None) -> None:
    payload = json.dumps(raw_json, default=str) if raw_json is not None else None
    conn.execute(
        text(
            """
            INSERT INTO raw_profiles (id, full_name, linkedin_url, raw_json, scrape_status, scraped_at, error_message)
            VALUES (:profile_id, :full_name, :linkedin_url, :raw_json, :scrape_status, :scraped_at, :error_message)
            ON CONFLICT(id) DO UPDATE SET
                full_name=excluded.full_name,
                linkedin_url=excluded.linkedin_url,
                raw_json=excluded.raw_json,
                scrape_status=excluded.scrape_status,
                scraped_at=excluded.scraped_at,
                error_message=excluded.error_message
            """
        ),
        {
            "profile_id": profile_id,
            "full_name": full_name,
            "linkedin_url": linkedin_url,
            "raw_json": payload,
            "scrape_status": scrape_status,
            "scraped_at": scraped_at,
            "error_message": error_message,
        },
    )


def get_saved_profile(conn, profile_id: str):
    return conn.execute(text("SELECT * FROM raw_profiles WHERE id = :profile_id"), {"profile_id": profile_id}).mappings().first()


def has_classification(conn, candidate_id: str) -> bool:
    row = conn.execute(
        text("SELECT 1 FROM classification_results WHERE candidate_id = :candidate_id"),
        {"candidate_id": candidate_id},
    ).first()
    return row is not None


def save_experience_rows(conn, candidate_id: str, rows: list[dict[str, Any]]) -> None:
    conn.execute(text("DELETE FROM experience WHERE candidate_id = :candidate_id"), {"candidate_id": candidate_id})
    for row in rows:
        conn.execute(
            text(
                """
                INSERT INTO experience (candidate_id, company, title, start_date, end_date, date_precision)
                VALUES (:candidate_id, :company, :title, :start_date, :end_date, :date_precision)
                """
            ),
            {
                "candidate_id": candidate_id,
                "company": row.get("company"),
                "title": row.get("title"),
                "start_date": row.get("start_date"),
                "end_date": row.get("end_date"),
                "date_precision": row.get("date_precision"),
            },
        )


def save_features(conn, candidate_id: str, features: dict[str, Any]) -> None:
    conn.execute(
        text(
            """
            INSERT INTO career_features (
                candidate_id, total_experience_years, num_companies, avg_tenure_years,
                median_tenure_years, shortest_tenure_years, jobs_under_12mo, promotion_count
            )
            VALUES (:candidate_id, :total_experience_years, :num_companies, :avg_tenure_years, :median_tenure_years, :shortest_tenure_years, :jobs_under_12mo, :promotion_count)
            ON CONFLICT(candidate_id) DO UPDATE SET
                total_experience_years=excluded.total_experience_years,
                num_companies=excluded.num_companies,
                avg_tenure_years=excluded.avg_tenure_years,
                median_tenure_years=excluded.median_tenure_years,
                shortest_tenure_years=excluded.shortest_tenure_years,
                jobs_under_12mo=excluded.jobs_under_12mo,
                promotion_count=excluded.promotion_count
            """
        ),
        {
            "candidate_id": candidate_id,
            "total_experience_years": features.get("total_experience_years"),
            "num_companies": features.get("num_companies"),
            "avg_tenure_years": features.get("avg_tenure_years"),
            "median_tenure_years": features.get("median_tenure_years"),
            "shortest_tenure_years": features.get("shortest_tenure_years"),
            "jobs_under_12mo": features.get("jobs_under_12mo"),
            "promotion_count": features.get("promotion_count"),
        },
    )


def save_classification(conn, candidate_id: str, category: str, explanation: str, flags: str | None, classified_at: str) -> None:
    conn.execute(
        text(
            """
            INSERT INTO classification_results (candidate_id, category, explanation, flags, classified_at)
            VALUES (:candidate_id, :category, :explanation, :flags, :classified_at)
            ON CONFLICT(candidate_id) DO UPDATE SET
                category=excluded.category,
                explanation=excluded.explanation,
                flags=excluded.flags,
                classified_at=excluded.classified_at
            """
        ),
        {
            "candidate_id": candidate_id,
            "category": category,
            "explanation": explanation,
            "flags": flags,
            "classified_at": classified_at,
        },
    )


def fetch_all_processed_candidates(conn):
    return conn.execute(
        text(
            """
            SELECT r.id, r.full_name, c.category, c.explanation, f.avg_tenure_years
            FROM raw_profiles r
            LEFT JOIN classification_results c ON c.candidate_id = r.id
            LEFT JOIN career_features f ON f.candidate_id = r.id
            WHERE r.scrape_status = 'success'
            ORDER BY r.full_name
            """
        )
    ).mappings().all()
