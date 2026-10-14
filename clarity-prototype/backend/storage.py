import json
import os
import sqlite3
import uuid
from datetime import datetime, timezone
from pathlib import Path


def now():
    return datetime.now(timezone.utc).isoformat()


def data_dir():
    path = Path(os.getenv("CLARITY_DATA_DIR", "data"))
    path.mkdir(parents=True, exist_ok=True)
    return path


def db():
    conn = sqlite3.connect(data_dir() / "clarity.sqlite3", timeout=15)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.executescript("""
        CREATE TABLE IF NOT EXISTS reviews (id TEXT PRIMARY KEY, payload TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS companies (id TEXT PRIMARY KEY, name TEXT, website TEXT UNIQUE, created_at TEXT);
        CREATE TABLE IF NOT EXISTS documents (id TEXT PRIMARY KEY, company_id TEXT, filename TEXT, sources TEXT);
        CREATE TABLE IF NOT EXISTS evaluations (id TEXT PRIMARY KEY, payload TEXT NOT NULL);
    """)
    return conn


def save_review(review):
    with db() as conn:
        conn.execute("INSERT OR REPLACE INTO reviews VALUES (?, ?)", (review["id"], json.dumps(review)))


def get_review(identifier):
    with db() as conn:
        row = conn.execute("SELECT payload FROM reviews WHERE id=?", (identifier,)).fetchone()
    return json.loads(row[0]) if row else None


def list_reviews():
    with db() as conn:
        rows = conn.execute("SELECT payload FROM reviews").fetchall()
    return sorted([json.loads(r[0]) for r in rows], key=lambda r: r["created_at"], reverse=True)


def company(name, website):
    with db() as conn:
        row = conn.execute("SELECT * FROM companies WHERE website=?", (website,)).fetchone()
        if row:
            return dict(row)
        result = dict(id=str(uuid.uuid4()), name=name, website=website, created_at=now())
        conn.execute("INSERT INTO companies VALUES (:id,:name,:website,:created_at)", result)
        return result


def companies():
    with db() as conn:
        rows = conn.execute("SELECT * FROM companies ORDER BY created_at DESC").fetchall()
        docs = conn.execute("SELECT id,company_id,filename FROM documents").fetchall()
    reviews = list_reviews()
    return [{**dict(r), "reviews": [v for v in reviews if v.get("company_id") == r["id"]], "documents": [dict(d) for d in docs if d["company_id"] == r["id"]]} for r in rows]


def recover_interrupted():
    for review in list_reviews():
        if review["status"] in ("queued", "running"):
            review.update(status="failed", error="The local server restarted during this review. Start a new review to try again.")
            save_review(review)
