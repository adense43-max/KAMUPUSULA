import os
import sqlite3
from pathlib import Path

DB_PATH = Path(os.getenv("KAMUPUSULA_DB", "kamupusula.db"))


def connect():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db():
    with connect() as db:
        db.executescript("""
        CREATE TABLE IF NOT EXISTS listings (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            institution TEXT NOT NULL,
            description TEXT NOT NULL DEFAULT '',
            source_url TEXT NOT NULL,
            last_checked_at TEXT NOT NULL,
            deadline TEXT,
            status TEXT NOT NULL DEFAULT 'pending' CHECK(status IN ('pending','approved','rejected')),
            source_name TEXT,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS favorites (
            user_id TEXT NOT NULL,
            listing_id INTEGER NOT NULL REFERENCES listings(id) ON DELETE CASCADE,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            PRIMARY KEY(user_id, listing_id)
        );
        CREATE INDEX IF NOT EXISTS idx_listings_status_deadline ON listings(status, deadline);
        CREATE TABLE IF NOT EXISTS listing_sources (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            listing_id INTEGER NOT NULL REFERENCES listings(id) ON DELETE CASCADE,
            source_url TEXT NOT NULL UNIQUE,
            source_name TEXT NOT NULL,
            last_checked_at TEXT NOT NULL,
            UNIQUE(listing_id, source_url)
        );
        CREATE INDEX IF NOT EXISTS idx_listing_sources_listing ON listing_sources(listing_id);

        CREATE TABLE IF NOT EXISTS user_profiles (
            user_id TEXT PRIMARY KEY,
            city TEXT,
            education_level TEXT,
            department TEXT,
            kpss_score_type TEXT,
            updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS saved_searches (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id TEXT NOT NULL,
            name TEXT NOT NULL,
            city TEXT,
            institution_type TEXT,
            education_level TEXT,
            department TEXT,
            kpss_score_type TEXT,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        );
        CREATE INDEX IF NOT EXISTS idx_saved_searches_user ON saved_searches(user_id);
        CREATE TABLE IF NOT EXISTS applications (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id TEXT NOT NULL,
            listing_id INTEGER NOT NULL REFERENCES listings(id) ON DELETE CASCADE,
            status TEXT NOT NULL DEFAULT 'applied',
            note TEXT NOT NULL DEFAULT '',
            result_date TEXT,
            exam_date TEXT,
            interview_date TEXT,
            updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(user_id, listing_id)
        );
        CREATE INDEX IF NOT EXISTS idx_applications_user ON applications(user_id);
        CREATE TABLE IF NOT EXISTS reminders (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id TEXT NOT NULL,
            listing_id INTEGER REFERENCES listings(id) ON DELETE CASCADE,
            kind TEXT NOT NULL,
            remind_at TEXT NOT NULL,
            note TEXT NOT NULL DEFAULT '',
            completed INTEGER NOT NULL DEFAULT 0,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        );
        CREATE INDEX IF NOT EXISTS idx_reminders_user_date ON reminders(user_id,remind_at);
        """)
        columns = {row["name"] for row in db.execute("PRAGMA table_info(listings)")}
        if "eligibility_rules" not in columns:
            db.execute("ALTER TABLE listings ADD COLUMN eligibility_rules TEXT NOT NULL DEFAULT '{}'")
        if "source_name" not in columns:
            db.execute("ALTER TABLE listings ADD COLUMN source_name TEXT")
        for column, declaration in {
            "city": "TEXT",
            "institution_type": "TEXT",
            "recruitment_type": "TEXT",
            "vacancy_count": "INTEGER",
            "application_method": "TEXT",
            "pdf_url": "TEXT",
        }.items():
            if column not in columns:
                db.execute(f"ALTER TABLE listings ADD COLUMN {column} {declaration}")
        db.execute("CREATE INDEX IF NOT EXISTS idx_listings_source_url ON listings(source_url)")
        # Preserve the original source and all newly discovered alternate links.
        db.execute("""INSERT OR IGNORE INTO listing_sources(listing_id,source_url,source_name,last_checked_at)
            SELECT id,source_url,COALESCE(source_name,'Manuel'),last_checked_at FROM listings""")
