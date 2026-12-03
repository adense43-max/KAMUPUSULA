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
        """)
        columns = {row["name"] for row in db.execute("PRAGMA table_info(listings)")}
        if "eligibility_rules" not in columns:
            db.execute("ALTER TABLE listings ADD COLUMN eligibility_rules TEXT NOT NULL DEFAULT '{}'")
        if "source_name" not in columns:
            db.execute("ALTER TABLE listings ADD COLUMN source_name TEXT")
        db.execute("CREATE INDEX IF NOT EXISTS idx_listings_source_url ON listings(source_url)")
        # Preserve the original source and all newly discovered alternate links.
        db.execute("""INSERT OR IGNORE INTO listing_sources(listing_id,source_url,source_name,last_checked_at)
            SELECT id,source_url,COALESCE(source_name,'Manuel'),last_checked_at FROM listings""")
