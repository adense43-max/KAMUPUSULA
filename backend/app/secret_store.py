"""Encrypted storage for administrator-managed provider credentials."""
import base64
import hashlib
import os

from cryptography.fernet import Fernet, InvalidToken

from .db import connect


_SECRET_NAME = "openai_api_key"


def _cipher():
    # Derive a purpose-specific encryption key from the existing stable session
    # secret. No new Render setting is needed; the secret must remain stable.
    master = os.getenv("KAMUPUSULA_SESSION_SECRET", "")
    if len(master) < 32:
        raise RuntimeError("KAMUPUSULA_SESSION_SECRET must contain at least 32 characters")
    material = hashlib.sha256(
        ("KamuPusula:admin-secret-storage:v1:" + master).encode("utf-8")
    ).digest()
    return Fernet(base64.urlsafe_b64encode(material))


def _ensure_table(db):
    db.execute("""CREATE TABLE IF NOT EXISTS admin_secrets (
        id INTEGER PRIMARY KEY,
        secret_name TEXT NOT NULL UNIQUE,
        encrypted_value TEXT NOT NULL,
        updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
    )""")


def store_openai_api_key(api_key):
    value = str(api_key or "").strip()
    if not value:
        raise ValueError("API key cannot be empty")
    encrypted = _cipher().encrypt(value.encode("utf-8")).decode("ascii")
    with connect() as db:
        _ensure_table(db)
        cursor = db.execute(
            "UPDATE admin_secrets SET encrypted_value=?, updated_at=CURRENT_TIMESTAMP WHERE id=1",
            (encrypted,),
        )
        if cursor.rowcount == 0:
            db.execute(
                "INSERT INTO admin_secrets (id, secret_name, encrypted_value) VALUES (1, ?, ?)",
                (_SECRET_NAME, encrypted),
            )


def get_stored_openai_api_key():
    with connect() as db:
        _ensure_table(db)
        row = db.execute(
            "SELECT encrypted_value FROM admin_secrets WHERE id=1 AND secret_name=?",
            (_SECRET_NAME,),
        ).fetchone()
    if not row:
        return None
    try:
        return _cipher().decrypt(str(row["encrypted_value"]).encode("ascii")).decode("utf-8")
    except (InvalidToken, ValueError, UnicodeError):
        return None


def get_openai_api_key():
    stored = get_stored_openai_api_key()
    return stored or os.getenv("OPENAI_API_KEY", "").strip()


def openai_api_key_status():
    stored = get_stored_openai_api_key()
    if stored:
        return {"configured": True, "source": "panel"}
    env_key = os.getenv("OPENAI_API_KEY", "").strip()
    return {"configured": bool(env_key), "source": "environment" if env_key else None}


def delete_openai_api_key():
    with connect() as db:
        _ensure_table(db)
        db.execute("DELETE FROM admin_secrets WHERE id=1")
