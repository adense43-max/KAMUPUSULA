"""Multi-provider AI gateway for KamuPusula.

Gemini is tried first, Groq is the free-quota fallback, and legacy OpenAI
support remains optional. Provider keys are read only from server env vars
(or the existing encrypted OpenAI secret store); never from public requests.
"""
import json
import os
import re
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import Request, urlopen


def _openai_key():
    try:
        from .secret_store import get_openai_api_key
        return get_openai_api_key() or os.getenv("OPENAI_API_KEY", "").strip()
    except Exception:
        return os.getenv("OPENAI_API_KEY", "").strip()


def configured_providers():
    try:
        from .secret_store import get_provider_api_key
        gemini_key = get_provider_api_key("gemini")
        groq_key = get_provider_api_key("groq")
    except Exception:
        gemini_key = os.getenv("GEMINI_API_KEY", "").strip()
        groq_key = os.getenv("GROQ_API_KEY", "").strip()
    keys = {
        "gemini": gemini_key,
        "groq": groq_key,
        "openai": _openai_key(),
    }
    configured = {name for name, key in keys.items() if key}
    requested = [x.strip().lower() for x in os.getenv(
        "KAMUPUSULA_AI_PROVIDER_ORDER", "gemini,groq"
    ).split(",") if x.strip()]
    # Never fall back to a paid OpenAI key implicitly. OpenAI is used only
    # when an administrator explicitly adds it to the provider-order setting.
    order = [name for name in requested if name in configured]
    return keys, order


def ai_enabled():
    _keys, order = configured_providers()
    return bool(order)


def _read_json_response(request, timeout):
    with urlopen(request, timeout=timeout) as response:
        return json.loads(response.read(1_500_000).decode("utf-8"))


def _safe_error(provider, exc):
    if isinstance(exc, HTTPError):
        # Do not return provider response bodies; they may echo request data.
        return f"{provider} HTTP {exc.code}"
    if isinstance(exc, URLError):
        return f"{provider} bağlantı hatası"
    if isinstance(exc, TimeoutError):
        return f"{provider} zaman aşımı"
    return f"{provider} yanıt biçimi okunamadı"


def _call_gemini(api_key, system_prompt, user_content, timeout, temperature):
    model = os.getenv("GEMINI_MODEL", "gemini-3.8-flash").strip() or "gemini-3.8-flash"
    endpoint = "https://generativelanguage.googleapis.com/v1beta/models/" + quote(model, safe="-._") + ":generateContent"
    payload = {
        "systemInstruction": {"parts": [{"text": system_prompt}]},
        "contents": [{"role": "user", "parts": [{"text": user_content}]}],
        "generationConfig": {
            "temperature": temperature,
            "responseMimeType": "application/json",
        },
    }
    request = Request(endpoint + "?key=" + quote(api_key, safe=""),
                      data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
                      headers={"Content-Type": "application/json", "Accept": "application/json"},
                      method="POST")
    body = _read_json_response(request, timeout)
    parts = body["candidates"][0]["content"]["parts"]
    raw = "".join(part.get("text", "") for part in parts if isinstance(part, dict))
    return json.loads(raw)


def _call_openai_compatible(provider, api_key, system_prompt, user_content, timeout, temperature):
    if provider == "groq":
        endpoint = "https://api.groq.com/openai/v1/chat/completions"
        model = os.getenv("GROQ_MODEL", "openai/gpt-oss-120b").strip() or "openai/gpt-oss-120b"
    else:
        endpoint = os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1/chat/completions").strip()
        model = os.getenv("OPENAI_MODEL", "gpt-4o-mini").strip() or "gpt-4o-mini"
    payload = {
        "model": model,
        "temperature": temperature,
        "response_format": {"type": "json_object"},
        **({"include_reasoning": False} if provider == "groq" and model.startswith("openai/gpt-oss-") else {}),
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_content},
        ],
    }
    request = Request(endpoint, data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
                      headers={"Authorization": f"Bearer {api_key}",
                               "Content-Type": "application/json", "Accept": "application/json"},
                      method="POST")
    body = _read_json_response(request, timeout)
    return json.loads(body["choices"][0]["message"]["content"])


def generate_json(system_prompt, user_content, timeout=45, temperature=0):
    """Try configured providers in order; return (JSON object, provider, safe error)."""
    keys, order = configured_providers()
    if not order:
        return None, None, "Gemini veya Groq API anahtarı yapılandırılmamış"
    failures = []
    for provider in order:
        try:
            if provider == "gemini":
                data = _call_gemini(keys[provider], system_prompt, user_content, timeout, temperature)
            else:
                data = _call_openai_compatible(provider, keys[provider], system_prompt,
                                               user_content, timeout, temperature)
            if not isinstance(data, dict):
                raise ValueError("JSON nesnesi bekleniyordu")
            return data, provider, None
        except (HTTPError, URLError, TimeoutError, KeyError, IndexError,
                TypeError, ValueError, json.JSONDecodeError) as exc:
            failures.append(_safe_error(provider, exc))
        except Exception:
            failures.append(f"{provider} beklenmeyen hata")
    return None, None, "; ".join(failures) or "Yapay zekâ sağlayıcıları yanıt vermedi"
