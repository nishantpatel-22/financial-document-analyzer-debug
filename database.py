"""
database.py — SQLite integration for storing job metadata and analysis results.
"""

import sqlite3
import datetime
import os

DB_PATH = os.getenv("DB_PATH", "financial_analyzer.db")


def get_connection() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    """Create tables if they don't exist. Safe to call multiple times."""
    with get_connection() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS jobs (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                file_id     TEXT    NOT NULL,
                filename    TEXT    NOT NULL,
                query       TEXT    NOT NULL,
                status      TEXT    NOT NULL DEFAULT 'pending',
                result      TEXT,
                created_at  TEXT    NOT NULL,
                updated_at  TEXT
            )
            """
        )
        conn.commit()


def save_job(file_id: str, filename: str, query: str) -> int:
    """Insert a new job and return its ID."""
    now = datetime.datetime.utcnow().isoformat()
    with get_connection() as conn:
        cursor = conn.execute(
            """
            INSERT INTO jobs (file_id, filename, query, status, created_at)
            VALUES (?, ?, ?, 'pending', ?)
            """,
            (file_id, filename, query, now),
        )
        conn.commit()
        return cursor.lastrowid


def update_job_result(job_id: int, result, status: str = "completed"):
    """
    Update a job with its result and status.
    result can be str or None (when marking as 'processing').
    """
    now = datetime.datetime.utcnow().isoformat()
    result_str = str(result) if result is not None else None
    with get_connection() as conn:
        conn.execute(
            """
            UPDATE jobs
            SET result = ?, status = ?, updated_at = ?
            WHERE id = ?
            """,
            (result_str, status, now, job_id),
        )
        conn.commit()


def get_job(job_id: int):
    """Fetch a single job by ID. Returns dict or None."""
    with get_connection() as conn:
        row = conn.execute(
            "SELECT * FROM jobs WHERE id = ?", (job_id,)
        ).fetchone()
        return dict(row) if row else None


def list_jobs(limit: int = 50):
    """Return most recent jobs up to limit."""
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT * FROM jobs ORDER BY created_at DESC LIMIT ?", (limit,)
        ).fetchall()
        return [dict(r) for r in rows]
