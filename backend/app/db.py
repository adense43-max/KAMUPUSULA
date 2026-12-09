import os
import re
import sqlite3
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit, parse_qsl, urlencode

DB_PATH = Path(os.getenv("KAMUPUSULA_DB", "kamupusula.db"))
DATABASE_URL = os.getenv("DATABASE_URL", "").strip()
USE_POSTGRES = DATABASE_URL.startswith(("postgres://", "postgresql://"))


class _PostgresCursor:
    def __init__(self, cursor, inserted_id=None):
        self._cursor = cursor
        self.lastrowid = inserted_id
        self.rowcount = cursor.rowcount

    def fetchone(self):
        return self._cursor.fetchone()

    def fetchall(self):
        return self._cursor.fetchall()


class _PostgresConnection:
    def __init__(self, connection):
        self._connection = connection

    def execute(self, sql, params=()):
        # Keep the API's existing qmark SQL portable across SQLite and PostgreSQL.
        statement = sql.replace("?", "%s")
        insert_table = re.match(r"\s*INSERT\s+INTO\s+(listings|saved_searches|reminders|admin_catalog|admin_content|admin_notifications|ai_dev_tasks|ai_dev_reports|admin_secrets|contact_messages|listing_comments)\b", statement, re.I)
        if insert_table and "RETURNING" not in statement.upper():
            statement = statement.rstrip().rstrip(";") + " RETURNING id"
        cursor = self._connection.execute(statement, params)
        inserted_id = None
        if insert_table:
            row = cursor.fetchone()
            if row:
                inserted_id = row["id"]
            # The insert statements above need lastrowid, not a result row.
            return _PostgresInsertCursor(cursor, inserted_id)
        return _PostgresCursor(cursor)

    def __enter__(self):
        self._connection.__enter__()
        return self

    def __exit__(self, exc_type, exc, tb):
        try:
            return self._connection.__exit__(exc_type, exc, tb)
        finally:
            self._connection.close()


class _PostgresInsertCursor(_PostgresCursor):
    def __init__(self, cursor, inserted_id):
        super().__init__(cursor, inserted_id)


def _postgres_url():
    parts = urlsplit(DATABASE_URL)
    query = dict(parse_qsl(parts.query, keep_blank_values=True))
    query.setdefault("sslmode", "require")
    return urlunsplit((parts.scheme, parts.netloc, parts.path, urlencode(query), parts.fragment))


def connect():
    if USE_POSTGRES:
        import psycopg
        from psycopg.rows import dict_row
        return _PostgresConnection(psycopg.connect(_postgres_url(), row_factory=dict_row))
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db():
    if USE_POSTGRES:
        # Additive, backwards-compatible metadata migration for existing production databases.
        with connect() as db:
            db.execute("SELECT 1")
            db.execute("""CREATE TABLE IF NOT EXISTS admin_catalog (id BIGSERIAL PRIMARY KEY, kind TEXT NOT NULL, value TEXT NOT NULL, description TEXT NOT NULL DEFAULT '', active BOOLEAN NOT NULL DEFAULT TRUE, created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP, UNIQUE(kind,value))""")
            db.execute("""CREATE TABLE IF NOT EXISTS admin_content (id BIGSERIAL PRIMARY KEY, content_type TEXT NOT NULL, title TEXT NOT NULL, body TEXT NOT NULL DEFAULT '', active BOOLEAN NOT NULL DEFAULT TRUE, updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP, seed_key TEXT)""")
            db.execute("ALTER TABLE admin_content ADD COLUMN IF NOT EXISTS seed_key TEXT")
            db.execute("CREATE UNIQUE INDEX IF NOT EXISTS idx_admin_content_seed_key ON admin_content(seed_key) WHERE seed_key IS NOT NULL")
            db.execute("""CREATE TABLE IF NOT EXISTS admin_notifications (
                id BIGSERIAL PRIMARY KEY,
                title TEXT NOT NULL,
                body TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'draft',
                created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
                sent_at TIMESTAMPTZ
            )""")
            db.execute("CREATE INDEX IF NOT EXISTS idx_admin_notifications_status_id ON admin_notifications(status,id)")
            db.execute("""CREATE TABLE IF NOT EXISTS news_articles (
                id BIGSERIAL PRIMARY KEY, title TEXT NOT NULL, slug TEXT NOT NULL UNIQUE,
                summary TEXT NOT NULL DEFAULT '', body TEXT NOT NULL DEFAULT '',
                category TEXT NOT NULL DEFAULT 'Genel', image_url TEXT, source_url TEXT,
                status TEXT NOT NULL DEFAULT 'draft', is_breaking BOOLEAN NOT NULL DEFAULT FALSE,
                published_at TIMESTAMPTZ, created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
            )""")
            db.execute("CREATE INDEX IF NOT EXISTS idx_news_articles_public ON news_articles(status,is_breaking,published_at DESC)")
            db.execute("""CREATE TABLE IF NOT EXISTS contact_messages (id BIGSERIAL PRIMARY KEY, name TEXT NOT NULL DEFAULT '', email TEXT NOT NULL, subject TEXT NOT NULL DEFAULT '', message TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'new', created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP, read_at TIMESTAMPTZ)""")
            db.execute("CREATE INDEX IF NOT EXISTS idx_contact_messages_status_created ON contact_messages(status,created_at DESC)")
            db.execute("""CREATE TABLE IF NOT EXISTS listing_comments (
                id BIGSERIAL PRIMARY KEY, listing_id BIGINT NOT NULL REFERENCES listings(id) ON DELETE CASCADE,
                author_name TEXT NOT NULL, body TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'published',
                moderation_reason TEXT, ip_hash TEXT NOT NULL,
                created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP, published_at TIMESTAMPTZ
            )""")
            db.execute("CREATE INDEX IF NOT EXISTS idx_listing_comments_public ON listing_comments(listing_id,status,created_at DESC)")
            db.execute("CREATE INDEX IF NOT EXISTS idx_listing_comments_ip_created ON listing_comments(ip_hash,created_at DESC)")
            db.execute("""CREATE TABLE IF NOT EXISTS ai_dev_tasks (id BIGSERIAL PRIMARY KEY, title TEXT NOT NULL, description TEXT NOT NULL, priority TEXT NOT NULL DEFAULT 'normal', status TEXT NOT NULL DEFAULT 'new', created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP)""")
            db.execute("""CREATE TABLE IF NOT EXISTS ai_dev_reports (id BIGSERIAL PRIMARY KEY, title TEXT NOT NULL, status TEXT NOT NULL, summary TEXT NOT NULL, details TEXT NOT NULL DEFAULT '{}', created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP)""")
            db.execute("""CREATE TABLE IF NOT EXISTS analytics_events (id BIGSERIAL PRIMARY KEY, visitor_id TEXT NOT NULL, path TEXT NOT NULL, referrer TEXT NOT NULL DEFAULT '', device TEXT NOT NULL DEFAULT 'unknown', created_at TIMESTAMPTZ NOT NULL)""")
            db.execute("CREATE INDEX IF NOT EXISTS idx_analytics_events_created ON analytics_events(created_at)")
            db.execute("CREATE INDEX IF NOT EXISTS idx_analytics_events_visitor ON analytics_events(visitor_id,created_at)")
            db.execute("""CREATE TABLE IF NOT EXISTS automatic_scan_runs (
                id BIGSERIAL PRIMARY KEY, job_id TEXT NOT NULL UNIQUE, "trigger" TEXT NOT NULL DEFAULT 'manual', run_type TEXT NOT NULL,
                status TEXT NOT NULL, started_at TEXT NOT NULL, finished_at TEXT,
                duration_seconds DOUBLE PRECISION, found_count INTEGER NOT NULL DEFAULT 0,
                added_count INTEGER NOT NULL DEFAULT 0, duplicate_count INTEGER NOT NULL DEFAULT 0,
                titles_json TEXT NOT NULL DEFAULT '[]', error TEXT
            )""")
            # Existing Supabase databases may have this table from an older
            # release without run_type. CREATE TABLE IF NOT EXISTS does not
            # add columns, so migrate it explicitly before scan history writes.
            db.execute("ALTER TABLE automatic_scan_runs ADD COLUMN IF NOT EXISTS run_type TEXT NOT NULL DEFAULT 'manual'")
            db.execute("""ALTER TABLE automatic_scan_runs ADD COLUMN IF NOT EXISTS "trigger" TEXT NOT NULL DEFAULT 'manual'""")
            db.execute("CREATE INDEX IF NOT EXISTS idx_automatic_scan_runs_started ON automatic_scan_runs(started_at)")
            db.execute("""CREATE TABLE IF NOT EXISTS ai_summary_jobs (
                id BIGSERIAL PRIMARY KEY, listing_id BIGINT NOT NULL UNIQUE REFERENCES listings(id) ON DELETE CASCADE,
                status TEXT NOT NULL DEFAULT 'queued', attempts INTEGER NOT NULL DEFAULT 0,
                next_attempt_at DOUBLE PRECISION NOT NULL DEFAULT 0, locked_at DOUBLE PRECISION,
                last_error TEXT, created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
            )""")
            db.execute("CREATE INDEX IF NOT EXISTS idx_ai_summary_jobs_due ON ai_summary_jobs(status,next_attempt_at,id)")
            # Source links must exist on PostgreSQL as well as SQLite. Keep the
            # original listing row and attach each additional source separately.
            db.execute("""CREATE TABLE IF NOT EXISTS listing_sources (
                id BIGSERIAL PRIMARY KEY,
                listing_id BIGINT NOT NULL REFERENCES listings(id) ON DELETE CASCADE,
                source_url TEXT NOT NULL UNIQUE,
                source_name TEXT NOT NULL,
                last_checked_at TEXT NOT NULL,
                UNIQUE(listing_id,source_url)
            )""")
            db.execute("CREATE INDEX IF NOT EXISTS idx_listing_sources_listing ON listing_sources(listing_id)")
            db.execute("""CREATE TABLE IF NOT EXISTS listing_ai_sources (
                id BIGSERIAL PRIMARY KEY,
                listing_id BIGINT NOT NULL REFERENCES listings(id) ON DELETE CASCADE,
                source_url TEXT NOT NULL,
                source_name TEXT NOT NULL,
                last_checked_at TEXT NOT NULL,
                UNIQUE(listing_id,source_url)
            )""")
            db.execute("CREATE INDEX IF NOT EXISTS idx_listing_ai_sources_listing ON listing_ai_sources(listing_id)")
            db.execute("""INSERT INTO listing_sources(listing_id,source_url,source_name,last_checked_at)
                SELECT id,source_url,COALESCE(source_name,'Manuel'),last_checked_at
                FROM listings ON CONFLICT DO NOTHING""")
            # Keep production PostgreSQL aligned with every metadata field used by
            # the API, including deployments created from the earlier minimal schema.
            for column, declaration in {
                "eligibility_rules": "JSONB NOT NULL DEFAULT '{}'::jsonb",
                "city": "TEXT",
                "institution_type": "TEXT",
                "recruitment_type": "TEXT",
                "vacancy_count": "INTEGER",
                "application_method": "TEXT",
                "pdf_url": "TEXT",
                "announcement_start_date": "TEXT",
                "application_start_date": "TEXT",
                "application_end_date": "TEXT",
                "positions": "JSONB NOT NULL DEFAULT '[]'::jsonb",
                "ai_readable_content": "TEXT",
                "ai_evidence": "JSONB NOT NULL DEFAULT '[]'::jsonb",
                "seo_title": "TEXT",
                "seo_description": "TEXT",
                "seo_keywords": "TEXT",
                "source_details": "JSONB NOT NULL DEFAULT '{}'::jsonb",
                "editorial_article": "TEXT",
                "editorial_article_status": "TEXT NOT NULL DEFAULT 'unassigned'",
                "editorial_pool_slot": "INTEGER",
                "editorial_article_word_count": "INTEGER",
                "editorial_article_hash": "TEXT",
                "editorial_source_hash": "TEXT",
                "editorial_article_error": "TEXT",
                "editorial_article_generated_at": "TEXT",
            }.items():
                db.execute(f"ALTER TABLE listings ADD COLUMN IF NOT EXISTS {column} {declaration}")
            db.execute("CREATE INDEX IF NOT EXISTS idx_listings_editorial_pool_slot ON listings(editorial_pool_slot)")
        return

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
        CREATE TABLE IF NOT EXISTS admin_catalog (id INTEGER PRIMARY KEY AUTOINCREMENT, kind TEXT NOT NULL, value TEXT NOT NULL, description TEXT NOT NULL DEFAULT '', active INTEGER NOT NULL DEFAULT 1, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP, UNIQUE(kind,value));
        CREATE TABLE IF NOT EXISTS admin_content (id INTEGER PRIMARY KEY AUTOINCREMENT, content_type TEXT NOT NULL, title TEXT NOT NULL, body TEXT NOT NULL DEFAULT '', active INTEGER NOT NULL DEFAULT 1, updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP, seed_key TEXT UNIQUE);
        CREATE INDEX IF NOT EXISTS idx_admin_catalog_kind ON admin_catalog(kind,active);
        CREATE INDEX IF NOT EXISTS idx_admin_content_type ON admin_content(content_type,active);
        CREATE TABLE IF NOT EXISTS admin_notifications (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            body TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'draft' CHECK(status IN ('draft','sent')),
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            sent_at TEXT
        );
        CREATE INDEX IF NOT EXISTS idx_admin_notifications_status_id ON admin_notifications(status,id);
        CREATE TABLE IF NOT EXISTS news_articles (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            slug TEXT NOT NULL UNIQUE,
            summary TEXT NOT NULL DEFAULT '',
            body TEXT NOT NULL DEFAULT '',
            category TEXT NOT NULL DEFAULT 'Genel',
            image_url TEXT,
            source_url TEXT,
            status TEXT NOT NULL DEFAULT 'draft' CHECK(status IN ('draft','published')),
            is_breaking INTEGER NOT NULL DEFAULT 0,
            published_at TEXT,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        );
        CREATE INDEX IF NOT EXISTS idx_news_articles_public ON news_articles(status,is_breaking,published_at);
        CREATE TABLE IF NOT EXISTS contact_messages (id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL DEFAULT '', email TEXT NOT NULL, subject TEXT NOT NULL DEFAULT '', message TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'new' CHECK(status IN ('new','read')), created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP, read_at TEXT);
        CREATE INDEX IF NOT EXISTS idx_contact_messages_status_created ON contact_messages(status,created_at);
        CREATE TABLE IF NOT EXISTS listing_comments (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            listing_id INTEGER NOT NULL REFERENCES listings(id) ON DELETE CASCADE,
            author_name TEXT NOT NULL,
            body TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'published' CHECK(status IN ('pending','published','rejected')),
            moderation_reason TEXT, ip_hash TEXT NOT NULL,
            created_at TEXT NOT NULL, published_at TEXT
        );
        CREATE INDEX IF NOT EXISTS idx_listing_comments_public ON listing_comments(listing_id,status,created_at);
        CREATE INDEX IF NOT EXISTS idx_listing_comments_ip_created ON listing_comments(ip_hash,created_at);
        CREATE TABLE IF NOT EXISTS ai_dev_tasks (id INTEGER PRIMARY KEY AUTOINCREMENT, title TEXT NOT NULL, description TEXT NOT NULL, priority TEXT NOT NULL DEFAULT 'normal', status TEXT NOT NULL DEFAULT 'new', created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);
        CREATE TABLE IF NOT EXISTS ai_dev_reports (id INTEGER PRIMARY KEY AUTOINCREMENT, title TEXT NOT NULL, status TEXT NOT NULL, summary TEXT NOT NULL, details TEXT NOT NULL DEFAULT '{}', created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);
        CREATE TABLE IF NOT EXISTS analytics_events (id INTEGER PRIMARY KEY AUTOINCREMENT, visitor_id TEXT NOT NULL, path TEXT NOT NULL, referrer TEXT NOT NULL DEFAULT '', device TEXT NOT NULL DEFAULT 'unknown', created_at TEXT NOT NULL);
        CREATE INDEX IF NOT EXISTS idx_analytics_events_created ON analytics_events(created_at);
        CREATE INDEX IF NOT EXISTS idx_analytics_events_visitor ON analytics_events(visitor_id,created_at);
        CREATE TABLE IF NOT EXISTS automatic_scan_runs (
            id INTEGER PRIMARY KEY AUTOINCREMENT, job_id TEXT NOT NULL UNIQUE, run_type TEXT NOT NULL,
            status TEXT NOT NULL, started_at TEXT NOT NULL, finished_at TEXT,
            duration_seconds REAL, found_count INTEGER NOT NULL DEFAULT 0,
            added_count INTEGER NOT NULL DEFAULT 0, duplicate_count INTEGER NOT NULL DEFAULT 0,
            titles_json TEXT NOT NULL DEFAULT '[]', error TEXT
        );
        CREATE INDEX IF NOT EXISTS idx_automatic_scan_runs_started ON automatic_scan_runs(started_at);
        CREATE TABLE IF NOT EXISTS ai_summary_jobs (
            id INTEGER PRIMARY KEY AUTOINCREMENT, listing_id INTEGER NOT NULL UNIQUE REFERENCES listings(id) ON DELETE CASCADE,
            status TEXT NOT NULL DEFAULT 'queued', attempts INTEGER NOT NULL DEFAULT 0,
            next_attempt_at REAL NOT NULL DEFAULT 0, locked_at REAL, last_error TEXT,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP, updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        );
        CREATE INDEX IF NOT EXISTS idx_ai_summary_jobs_due ON ai_summary_jobs(status,next_attempt_at,id);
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
        CREATE TABLE IF NOT EXISTS listing_ai_sources (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            listing_id INTEGER NOT NULL REFERENCES listings(id) ON DELETE CASCADE,
            source_url TEXT NOT NULL,
            source_name TEXT NOT NULL,
            last_checked_at TEXT NOT NULL,
            UNIQUE(listing_id, source_url)
        );
        CREATE INDEX IF NOT EXISTS idx_listing_ai_sources_listing ON listing_ai_sources(listing_id);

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
            "announcement_start_date": "TEXT",
            "application_start_date": "TEXT",
            "application_end_date": "TEXT",
            "positions": "TEXT NOT NULL DEFAULT '[]'",
            "ai_readable_content": "TEXT",
            "ai_evidence": "TEXT NOT NULL DEFAULT '[]'",
            "seo_title": "TEXT",
            "seo_description": "TEXT",
            "seo_keywords": "TEXT",
            "source_details": "TEXT NOT NULL DEFAULT '{}'",
            "editorial_article": "TEXT",
            "editorial_article_status": "TEXT NOT NULL DEFAULT 'unassigned'",
            "editorial_pool_slot": "INTEGER",
            "editorial_article_word_count": "INTEGER",
            "editorial_article_hash": "TEXT",
            "editorial_source_hash": "TEXT",
            "editorial_article_error": "TEXT",
            "editorial_article_generated_at": "TEXT",
        }.items():
            if column not in columns:
                db.execute(f"ALTER TABLE listings ADD COLUMN {column} {declaration}")
        content_columns = {row["name"] for row in db.execute("PRAGMA table_info(admin_content)")}
        if "seed_key" not in content_columns:
            db.execute("ALTER TABLE admin_content ADD COLUMN seed_key TEXT")
        db.execute("CREATE UNIQUE INDEX IF NOT EXISTS idx_admin_content_seed_key ON admin_content(seed_key) WHERE seed_key IS NOT NULL")
        db.execute("CREATE INDEX IF NOT EXISTS idx_listings_source_url ON listings(source_url)")
        db.execute("CREATE INDEX IF NOT EXISTS idx_listings_editorial_pool_slot ON listings(editorial_pool_slot)")
        db.execute("""INSERT OR IGNORE INTO listing_sources(listing_id,source_url,source_name,last_checked_at)
            SELECT id,source_url,COALESCE(source_name,'Manuel'),last_checked_at FROM listings""")
