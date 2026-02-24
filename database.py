import sqlite3
import re
from datetime import datetime, timezone

DB_PATH = "research.db"

_CREATE_TABLE = """
CREATE TABLE IF NOT EXISTS sessions (
    id        INTEGER PRIMARY KEY AUTOINCREMENT,
    query     TEXT    NOT NULL,
    plan      TEXT,
    final_answer TEXT,
    confidence TEXT,
    timestamp TEXT    NOT NULL
)
"""


def _get_connection() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.execute(_CREATE_TABLE)
    conn.commit()
    return conn


def _extract_confidence(report: str) -> str:
    # New format: **84% — High**
    match = re.search(r"\*\*(\d{1,3}%)\s*[—–-]", report)
    if match:
        return match.group(1)
    # Legacy format: Confidence Score: 84%
    match = re.search(r"Confidence Score:\s*(\d{1,3}%)", report)
    if match:
        return match.group(1)
    match = re.search(r"\b(Low|Medium|High)\b", report)
    if match:
        return match.group(1)
    return "Unknown"


def save_session(query: str, plan: str, final_answer: str) -> int:
    confidence = _extract_confidence(final_answer)
    timestamp = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")

    conn = _get_connection()
    try:
        cursor = conn.execute(
            "INSERT INTO sessions (query, plan, final_answer, confidence, timestamp) VALUES (?, ?, ?, ?, ?)",
            (query, plan, final_answer, confidence, timestamp),
        )
        conn.commit()
        return cursor.lastrowid
    finally:
        conn.close()
