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


_PROVIDER_SECRET_IDS = {"gemini": 2, "groq": 3, "exa": 4}
_PROVIDER_ENV_NAMES = {"gemini": "GEMINI_API_KEY", "groq": "GROQ_API_KEY", "exa": "EXA_API_KEY"}


def _provider_name(provider):
    name = str(provider or "").strip().lower()
    if name not in _PROVIDER_SECRET_IDS:
        raise ValueError("Unsupported AI provider")
    return name


def store_provider_api_key(provider, api_key):
    name = _provider_name(provider)
    value = str(api_key or "").strip()
    if not value:
        raise ValueError("API key cannot be empty")
    encrypted = _cipher().encrypt(value.encode("utf-8")).decode("ascii")
    with connect() as db:
        _ensure_table(db)
        db.execute(
            """INSERT INTO admin_secrets (id, secret_name, encrypted_value)
               VALUES (?, ?, ?)
               ON CONFLICT(secret_name) DO UPDATE SET
               encrypted_value=excluded.encrypted_value, updated_at=CURRENT_TIMESTAMP""",
            (_PROVIDER_SECRET_IDS[name], name + "_api_key", encrypted),
        )


def get_stored_provider_api_key(provider):
    name = _provider_name(provider)
    with connect() as db:
        _ensure_table(db)
        row = db.execute(
            "SELECT encrypted_value FROM admin_secrets WHERE id=? AND secret_name=?",
            (_PROVIDER_SECRET_IDS[name], name + "_api_key"),
        ).fetchone()
    if not row:
        return None
    try:
        return _cipher().decrypt(str(row["encrypted_value"]).encode("ascii")).decode("utf-8")
    except (InvalidToken, ValueError, UnicodeError):
        return None


def get_provider_api_key(provider):
    name = _provider_name(provider)
    stored = get_stored_provider_api_key(name)
    return stored or os.getenv(_PROVIDER_ENV_NAMES[name], "").strip()


def provider_api_key_status(provider):
    name = _provider_name(provider)
    if get_stored_provider_api_key(name):
        return {"configured": True, "source": "panel"}
    env_key = os.getenv(_PROVIDER_ENV_NAMES[name], "").strip()
    return {"configured": bool(env_key), "source": "environment" if env_key else None}


def delete_provider_api_key(provider):
    name = _provider_name(provider)
    with connect() as db:
        _ensure_table(db)
        db.execute(
            "DELETE FROM admin_secrets WHERE id=? AND secret_name=?",
            (_PROVIDER_SECRET_IDS[name], name + "_api_key"),
        )


_CLOUDFLARE_ACCOUNT_SECRET_ID = 5
_CLOUDFLARE_TOKEN_SECRET_ID = 6


def _store_named_secret(secret_id, secret_name, value):
    encrypted = _cipher().encrypt(str(value).strip().encode("utf-8")).decode("ascii")
    with connect() as db:
        _ensure_table(db)
        db.execute(
            """INSERT INTO admin_secrets (id, secret_name, encrypted_value)
               VALUES (?, ?, ?)
               ON CONFLICT(secret_name) DO UPDATE SET
               encrypted_value=excluded.encrypted_value, updated_at=CURRENT_TIMESTAMP""",
            (secret_id, secret_name, encrypted),
        )


def _get_named_secret(secret_id, secret_name):
    with connect() as db:
        _ensure_table(db)
        row = db.execute(
            "SELECT encrypted_value FROM admin_secrets WHERE id=? AND secret_name=?",
            (secret_id, secret_name),
        ).fetchone()
    if not row:
        return None
    try:
        return _cipher().decrypt(str(row["encrypted_value"]).encode("ascii")).decode("utf-8")
    except (InvalidToken, ValueError, UnicodeError):
        return None


def store_cloudflare_credentials(account_id, api_token):
    account = str(account_id or "").strip()
    token = str(api_token or "").strip()
    if not account or not token:
        raise ValueError("Cloudflare Account ID ve API Token gereklidir")
    _store_named_secret(_CLOUDFLARE_ACCOUNT_SECRET_ID, "cloudflare_account_id", account)
    _store_named_secret(_CLOUDFLARE_TOKEN_SECRET_ID, "cloudflare_api_token", token)


def get_cloudflare_credentials():
    account = _get_named_secret(_CLOUDFLARE_ACCOUNT_SECRET_ID, "cloudflare_account_id")
    token = _get_named_secret(_CLOUDFLARE_TOKEN_SECRET_ID, "cloudflare_api_token")
    account = account or os.getenv("CLOUDFLARE_ACCOUNT_ID", "").strip()
    token = token or os.getenv("CLOUDFLARE_API_TOKEN", "").strip()
    return account, token


def cloudflare_credentials_status():
    stored_account = _get_named_secret(_CLOUDFLARE_ACCOUNT_SECRET_ID, "cloudflare_account_id")
    stored_token = _get_named_secret(_CLOUDFLARE_TOKEN_SECRET_ID, "cloudflare_api_token")
    account, token = get_cloudflare_credentials()
    if stored_account and stored_token:
        source = "panel"
    elif account and token:
        source = "environment"
    else:
        source = "panel" if stored_account or stored_token else ("environment" if account or token else None)
    return {"configured": bool(account and token), "source": source,
            "account_id_configured": bool(account), "api_token_configured": bool(token)}


def delete_cloudflare_credentials():
    with connect() as db:
        _ensure_table(db)
        db.execute(
            "DELETE FROM admin_secrets WHERE (id=? AND secret_name=?) OR (id=? AND secret_name=?)",
            (_CLOUDFLARE_ACCOUNT_SECRET_ID, "cloudflare_account_id",
             _CLOUDFLARE_TOKEN_SECRET_ID, "cloudflare_api_token"),
        )
