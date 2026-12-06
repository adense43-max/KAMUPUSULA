import sqlite3

import pytest

from app import db
from app import secret_store


def test_openai_key_is_encrypted_at_rest_and_never_returned_in_status(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DB_PATH", tmp_path / "settings.db")
    monkeypatch.setattr(db, "USE_POSTGRES", False)
    monkeypatch.setenv("KAMUPUSULA_SESSION_SECRET", "stable-test-secret-with-at-least-32-characters")
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)

    secret_store.store_openai_api_key("sk-proj-test-secret-value-123456789")

    assert secret_store.get_openai_api_key() == "sk-proj-test-secret-value-123456789"
    status = secret_store.openai_api_key_status()
    assert status == {"configured": True, "source": "panel"}
    assert "sk-proj" not in str(status)

    with sqlite3.connect(db.DB_PATH) as conn:
        stored = conn.execute("SELECT encrypted_value FROM admin_secrets WHERE id=1").fetchone()[0]
    assert stored != "sk-proj-test-secret-value-123456789"
    assert "sk-proj" not in stored


def test_openai_key_uses_environment_as_fallback(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DB_PATH", tmp_path / "settings.db")
    monkeypatch.setattr(db, "USE_POSTGRES", False)
    monkeypatch.setenv("KAMUPUSULA_SESSION_SECRET", "stable-test-secret-with-at-least-32-characters")
    monkeypatch.setenv("OPENAI_API_KEY", "sk-env-fallback-key-123456789")

    assert secret_store.get_openai_api_key() == "sk-env-fallback-key-123456789"
    assert secret_store.openai_api_key_status() == {"configured": True, "source": "environment"}


def test_openai_key_storage_requires_stable_server_secret(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DB_PATH", tmp_path / "settings.db")
    monkeypatch.setattr(db, "USE_POSTGRES", False)
    monkeypatch.delenv("KAMUPUSULA_SESSION_SECRET", raising=False)

    with pytest.raises(RuntimeError):
        secret_store.store_openai_api_key("sk-proj-test-secret-value-123456789")


def test_provider_keys_are_encrypted_and_environment_fallback_is_supported(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DB_PATH", tmp_path / "providers.db")
    monkeypatch.setattr(db, "USE_POSTGRES", False)
    monkeypatch.setenv("KAMUPUSULA_SESSION_SECRET", "stable-test-secret-with-at-least-32-characters")
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.delenv("GROQ_API_KEY", raising=False)

    secret_store.store_provider_api_key("gemini", "gemini-test-secret-value-123456789")
    secret_store.store_provider_api_key("groq", "groq-test-secret-value-123456789")

    assert secret_store.get_provider_api_key("gemini") == "gemini-test-secret-value-123456789"
    assert secret_store.get_provider_api_key("groq") == "groq-test-secret-value-123456789"
    assert secret_store.provider_api_key_status("gemini") == {"configured": True, "source": "panel"}
    assert secret_store.provider_api_key_status("groq") == {"configured": True, "source": "panel"}

    with sqlite3.connect(db.DB_PATH) as conn:
        values = conn.execute("SELECT encrypted_value FROM admin_secrets WHERE id IN (2,3)").fetchall()
    assert all("secret-value" not in value[0] for value in values)

    secret_store.delete_provider_api_key("gemini")
    assert secret_store.provider_api_key_status("gemini") == {"configured": False, "source": None}
    monkeypatch.setenv("GROQ_API_KEY", "groq-env-fallback-key-123456789")
    secret_store.delete_provider_api_key("groq")
    assert secret_store.provider_api_key_status("groq") == {"configured": True, "source": "environment"}
