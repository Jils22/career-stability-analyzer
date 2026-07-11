import json
import sqlite3
from pathlib import Path
from typing import Any

from src.config import CONFIG


def _db_path() -> Path:
    database_url = CONFIG.DATABASE_URL
    if database_url.startswith("sqlite:///./"):
        return (Path(__file__).resolve().parent.parent / database_url.replace("sqlite:///./", "")).resolve()
    if database_url.startswith("sqlite://"):
        return Path(database_url.replace("sqlite://", "")).resolve()
    return Path(database_url).resolve()


def get_connection() -> sqlite3.Connection:
    db_path = _db_path()
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db() -> None:
    conn = get_connection()
    with conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS raw_profiles (
                id TEXT PRIMARY KEY,
                full_name TEXT,
                linkedin_url TEXT,
                raw_json TEXT,
                scrape_status TEXT DEFAULT 'pending',
                scraped_at TEXT
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS experience (
                candidate_id TEXT,
                company TEXT,
                title TEXT,
                start_date TEXT,
                end_date TEXT,
                date_precision TEXT
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS career_features (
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
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS classification_results (
                candidate_id TEXT PRIMARY KEY,
                category TEXT,
                explanation TEXT,
                flags TEXT,
                classified_at TEXT
            )
            """
        )
    conn.close()


def save_raw_profile(conn: sqlite3.Connection, profile_id: str, full_name: str, linkedin_url: str, raw_json: dict[str, Any] | None, scrape_status: str, scraped_at: str | None = None) -> None:
    payload = json.dumps(raw_json, default=str) if raw_json is not None else None
    conn.execute(
        """
        INSERT INTO raw_profiles (id, full_name, linkedin_url, raw_json, scrape_status, scraped_at)
        VALUES (?, ?, ?, ?, ?, ?)
        ON CONFLICT(id) DO UPDATE SET
            full_name=excluded.full_name,
            linkedin_url=excluded.linkedin_url,
            raw_json=excluded.raw_json,
            scrape_status=excluded.scrape_status,
            scraped_at=excluded.scraped_at
        """,
        (profile_id, full_name, linkedin_url, payload, scrape_status, scraped_at),
    )


def get_saved_profile(conn: sqlite3.Connection, profile_id: str):
    return conn.execute("SELECT * FROM raw_profiles WHERE id = ?", (profile_id,)).fetchone()


def save_experience_rows(conn: sqlite3.Connection, candidate_id: str, rows: list[dict[str, Any]]) -> None:
    conn.execute("DELETE FROM experience WHERE candidate_id = ?", (candidate_id,))
    for row in rows:
        conn.execute(
            """
            INSERT INTO experience (candidate_id, company, title, start_date, end_date, date_precision)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                candidate_id,
                row.get("company"),
                row.get("title"),
                row.get("start_date"),
                row.get("end_date"),
                row.get("date_precision"),
            ),
        )


def save_features(conn: sqlite3.Connection, candidate_id: str, features: dict[str, Any]) -> None:
    conn.execute(
        """
        INSERT INTO career_features (
            candidate_id, total_experience_years, num_companies, avg_tenure_years,
            median_tenure_years, shortest_tenure_years, jobs_under_12mo, promotion_count
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(candidate_id) DO UPDATE SET
            total_experience_years=excluded.total_experience_years,
            num_companies=excluded.num_companies,
            avg_tenure_years=excluded.avg_tenure_years,
            median_tenure_years=excluded.median_tenure_years,
            shortest_tenure_years=excluded.shortest_tenure_years,
            jobs_under_12mo=excluded.jobs_under_12mo,
            promotion_count=excluded.promotion_count
        """,
        (
            candidate_id,
            features.get("total_experience_years"),
            features.get("num_companies"),
            features.get("avg_tenure_years"),
            features.get("median_tenure_years"),
            features.get("shortest_tenure_years"),
            features.get("jobs_under_12mo"),
            features.get("promotion_count"),
        ),
    )


def save_classification(conn: sqlite3.Connection, candidate_id: str, category: str, explanation: str, flags: str | None, classified_at: str) -> None:
    conn.execute(
        """
        INSERT INTO classification_results (candidate_id, category, explanation, flags, classified_at)
        VALUES (?, ?, ?, ?, ?)
        ON CONFLICT(candidate_id) DO UPDATE SET
            category=excluded.category,
            explanation=excluded.explanation,
            flags=excluded.flags,
            classified_at=excluded.classified_at
        """,
        (candidate_id, category, explanation, flags, classified_at),
    )


def fetch_all_processed_candidates(conn: sqlite3.Connection):
    return conn.execute(
        """
        SELECT r.id, r.full_name, c.category, c.explanation, f.avg_tenure_years
        FROM raw_profiles r
        LEFT JOIN classification_results c ON c.candidate_id = r.id
        LEFT JOIN career_features f ON f.candidate_id = r.id
        WHERE r.scrape_status = 'success'
        ORDER BY r.full_name
        """
    ).fetchall()
