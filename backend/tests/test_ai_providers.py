import json

from app import ai_providers


def test_provider_order_excludes_blocked_groq_by_default(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "gemini-test")
    monkeypatch.setenv("GROQ_API_KEY", "groq-test")
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.setattr(ai_providers, "_openai_key", lambda: "")
    monkeypatch.setenv("KAMUPUSULA_AI_PROVIDER_ORDER", "gemini,groq")
    monkeypatch.delenv("KAMUPUSULA_ENABLE_GROQ", raising=False)
    keys, order = ai_providers.configured_providers()
    assert order == ["gemini"]
    assert keys["gemini"] == "gemini-test"
    assert keys["groq"] == "groq-test"


def test_exa_key_is_reported_without_becoming_an_ai_provider(monkeypatch):
    from app import secret_store

    monkeypatch.setattr(
        secret_store,
        "get_provider_api_key",
        lambda provider: {"gemini": "gemini-test", "exa": "exa-test"}.get(provider, ""),
    )
    monkeypatch.setattr(ai_providers, "_openai_key", lambda: "")
    monkeypatch.setenv("KAMUPUSULA_AI_PROVIDER_ORDER", "gemini")
    monkeypatch.delenv("KAMUPUSULA_ENABLE_GROQ", raising=False)

    keys, order = ai_providers.configured_providers()
    assert keys["exa"] == "exa-test"
    assert order == ["gemini"]


def test_ai_disabled_without_any_provider_key(monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.setattr(ai_providers, "_openai_key", lambda: "")
    monkeypatch.setenv("KAMUPUSULA_AI_PROVIDER_ORDER", "gemini,groq")
    monkeypatch.delenv("KAMUPUSULA_ENABLE_GROQ", raising=False)
    assert ai_providers.ai_enabled() is False


def test_groq_fallback_is_used_when_gemini_fails(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "gemini-test")
    monkeypatch.setenv("GROQ_API_KEY", "groq-test")
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.setenv("KAMUPUSULA_AI_PROVIDER_ORDER", "gemini,groq")
    monkeypatch.setenv("KAMUPUSULA_ENABLE_GROQ", "true")

    def fail_gemini(*args, **kwargs):
        raise ValueError("simulated provider failure")

    def groq_ok(*args, **kwargs):
        return {"summary": "Doğrulanmış örnek özet"}

    monkeypatch.setattr(ai_providers, "_call_gemini", fail_gemini)
    monkeypatch.setattr(ai_providers, "_call_openai_compatible",
                        lambda provider, *args, **kwargs: groq_ok() if provider == "groq" else {})
    data, provider, error = ai_providers.generate_json(
        "system", json.dumps({"notice": "public notice"}), timeout=1
    )
    assert data == {"summary": "Doğrulanmış örnek özet"}
    assert provider == "groq"
    assert error is None


def test_openai_is_not_an_implicit_fallback(monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    monkeypatch.setattr(ai_providers, "_openai_key", lambda: "openai-test")
    monkeypatch.delenv("KAMUPUSULA_AI_PROVIDER_ORDER", raising=False)
    _keys, order = ai_providers.configured_providers()
    assert order == []



def test_gemini_schema_uses_native_schema_type_names():
    converted = ai_providers._gemini_schema({
        "type": "object",
        "properties": {
            "title": {"type": "string"},
            "count": {"type": "integer"},
            "items": {"type": "array", "items": {"type": "string"}},
        },
        "required": ["title", "count", "items"],
        "additionalProperties": False,
    })
    assert converted["type"] == "OBJECT"
    assert converted["properties"]["title"]["type"] == "STRING"
    assert converted["properties"]["count"]["type"] == "INTEGER"
    assert converted["properties"]["items"]["type"] == "ARRAY"
    assert converted["properties"]["items"]["items"]["type"] == "STRING"


def test_gemini_429_enters_cooldown_and_prevents_repeated_requests(monkeypatch):
    from io import BytesIO
    from urllib.error import HTTPError

    monkeypatch.setenv("GEMINI_API_KEY", "gemini-test")
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.setenv("KAMUPUSULA_AI_PROVIDER_ORDER", "gemini")
    monkeypatch.setattr(ai_providers, "_openai_key", lambda: "")
    ai_providers._PROVIDER_COOLDOWNS.clear()
    calls = {"count": 0}

    def rate_limited(*args, **kwargs):
        calls["count"] += 1
        raise HTTPError("https://example.test", 429, "Too Many Requests", {}, BytesIO(b"{}"))

    monkeypatch.setattr(ai_providers, "_call_gemini", rate_limited)
    first = ai_providers.generate_json("system", "content", timeout=1)
    second = ai_providers.generate_json("system", "content", timeout=1)
    assert first[0] is None
    assert second[0] is None
    assert calls["count"] == 1
    ai_providers._PROVIDER_COOLDOWNS.clear()
