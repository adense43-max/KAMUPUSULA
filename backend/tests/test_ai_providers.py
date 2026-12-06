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
