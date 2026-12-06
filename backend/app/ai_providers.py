"""Multi-provider AI gateway for KamuPusula.

Gemini is the primary extraction model. Cloudflare Workers AI is used only
as a temporary fallback while Gemini is rate-limited or unavailable.
Provider credentials are read only from encrypted server storage or
environment variables.
"""
import json
import os
import re
import time
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import Request, urlopen


def _openai_key():
    try:
        from .secret_store import get_openai_api_key
        return get_openai_api_key() or os.getenv("OPENAI_API_KEY", "").strip()
    except Exception:
        return os.getenv("OPENAI_API_KEY", "").strip()


_PROVIDER_COOLDOWNS = {}


def configured_providers():
    try:
        from .secret_store import get_provider_api_key
        gemini_key = get_provider_api_key("gemini")
        groq_key = get_provider_api_key("groq")
        exa_key = get_provider_api_key("exa")
    except Exception:
        gemini_key = os.getenv("GEMINI_API_KEY", "").strip()
        groq_key = os.getenv("GROQ_API_KEY", "").strip()
        exa_key = os.getenv("EXA_API_KEY", "").strip()
    try:
        from .secret_store import get_cloudflare_credentials
        cloudflare_account, cloudflare_token = get_cloudflare_credentials()
    except Exception:
        cloudflare_token = os.getenv("CLOUDFLARE_API_TOKEN", "").strip()
        cloudflare_account = os.getenv("CLOUDFLARE_ACCOUNT_ID", "").strip()
    # Exa is a web-search credential, not an LLM provider. Cloudflare requires
    # both its account ID and API token before it is considered configured.
    keys = {"gemini": gemini_key, "groq": groq_key, "exa": exa_key,
            "openai": _openai_key(),
            "cloudflare": cloudflare_token if cloudflare_account else ""}
    configured = {name for name, key in keys.items() if key}
    requested = [x.strip().lower() for x in os.getenv(
        "KAMUPUSULA_AI_PROVIDER_ORDER", "gemini,cloudflare"
    ).split(",") if x.strip()]
    # Groq currently returns HTTP 403 from production. Keep it opt-in.
    groq_enabled = os.getenv("KAMUPUSULA_ENABLE_GROQ", "").strip().lower() in {"1", "true", "yes"}
    order = [name for name in requested if name in configured]
    # Keep Cloudflare strictly behind Gemini even if an older Render setting
    # still contains only "gemini" in KAMUPUSULA_AI_PROVIDER_ORDER.
    if "cloudflare" in configured and "cloudflare" not in order:
        if "gemini" in order:
            order.insert(order.index("gemini") + 1, "cloudflare")
        else:
            order.append("cloudflare")
    if not groq_enabled:
        order = [name for name in order if name != "groq"]
    return keys, order


def ai_enabled():
    # Provider credentials may remain stored for a possible future opt-in,
    # but no external AI service is called unless explicitly re-enabled.
    enabled = os.getenv("KAMUPUSULA_AI_ENABLED", "false").strip().lower() in {"1", "true", "yes"}
    if not enabled:
        return False
    _keys, order = configured_providers()
    return bool(order)


def _read_json_response(request, timeout):
    with urlopen(request, timeout=timeout) as response:
        return json.loads(response.read(1_500_000).decode("utf-8"))


def _safe_error(provider, exc):
    if isinstance(exc, HTTPError):
        detail=""
        try:
            raw_body=exc.read(1200).decode("utf-8","replace")
            payload=json.loads(raw_body)
            error=payload.get("error") if isinstance(payload,dict) else None
            if isinstance(error,dict):
                detail=str(error.get("message") or error.get("code") or "")
            elif isinstance(error,str):
                detail=error
            if not detail and isinstance(payload,dict):
                detail=str(payload.get("message") or payload.get("detail") or "")
            if not detail:
                detail=re.sub(r"<[^>]+>"," ",raw_body)
                detail=" ".join(detail.split())
        except Exception:
            detail=""
        detail=re.sub(r"(?i)bearer\s+[^\s,;]+","Bearer [redacted]",detail)
        detail=re.sub(r"\b(?:gsk|AIza|sk)-[A-Za-z0-9_-]{8,}\b","[redacted]",detail)
        return f"{provider} HTTP {exc.code}"+(f": {detail[:180]}" if detail else "")
    if isinstance(exc, URLError):
        return f"{provider} bağlantı hatası"
    if isinstance(exc, TimeoutError):
        return f"{provider} zaman aşımı"
    return f"{provider} yanıt biçimi okunamadı"


def _gemini_schema(schema):
    """Translate the small JSON Schema subset into Gemini REST Schema types."""
    if not isinstance(schema, dict):
        return schema
    result = {}
    type_map = {"object": "OBJECT", "array": "ARRAY", "string": "STRING",
                "integer": "INTEGER", "number": "NUMBER", "boolean": "BOOLEAN"}
    for key, value in schema.items():
        if key == "type" and isinstance(value, str):
            result[key] = type_map.get(value, value.upper())
        elif key == "properties" and isinstance(value, dict):
            result[key] = {name: _gemini_schema(item) for name, item in value.items()}
        elif key == "items" and isinstance(value, dict):
            result[key] = _gemini_schema(value)
        elif key in {"required", "description", "enum", "nullable", "format"}:
            result[key] = value
    return result


def _call_gemini(api_key, system_prompt, user_content, timeout, temperature, schema=None):
    model = os.getenv("GEMINI_MODEL", "gemini-3.8-flash").strip() or "gemini-3.8-flash"
    endpoint = "https://generativelanguage.googleapis.com/v1beta/models/" + quote(model, safe="-._") + ":generateContent"
    generation = {"responseMimeType": "application/json"}
    # Gemini 3 models perform best with their documented default temperature.
    if not model.startswith("gemini-3"):
        generation["temperature"] = temperature
    if schema:
        generation["responseSchema"] = _gemini_schema(schema)
    payload = {
        "systemInstruction": {"parts": [{"text": system_prompt}]},
        "contents": [{"role": "user", "parts": [{"text": user_content}]}],
        "generationConfig": generation,
    }
    request = Request(endpoint,
                      data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
                      headers={"Content-Type": "application/json", "Accept": "application/json", "x-goog-api-key": api_key},
                      method="POST")
    body = _read_json_response(request, timeout)
    candidates = body.get("candidates") or []
    if not candidates:
        raise ValueError("Gemini boş aday yanıtı döndürdü")
    parts = candidates[0].get("content", {}).get("parts", [])
    raw = "".join(part.get("text", "") for part in parts if isinstance(part, dict))
    if not raw.strip():
        raise ValueError("Gemini boş metin döndürdü")
    return json.loads(raw)


def _call_cloudflare(api_token, system_prompt, user_content, timeout, temperature, schema=None):
    """Call Cloudflare Workers AI through its OpenAI-compatible chat endpoint."""
    try:
        from .secret_store import get_cloudflare_credentials
        account_id, _stored_token = get_cloudflare_credentials()
    except Exception:
        account_id = ""
    account_id = (account_id or os.getenv("CLOUDFLARE_ACCOUNT_ID", "")).strip()
    if not account_id:
        raise ValueError("Cloudflare Account ID yapılandırılmamış")
    model = os.getenv(
        "CLOUDFLARE_AI_MODEL", "@cf/meta/llama-3.3-70b-instruct-fp8-fast"
    ).strip() or "@cf/meta/llama-3.3-70b-instruct-fp8-fast"
    endpoint = (
        "https://api.cloudflare.com/client/v4/accounts/"
        + quote(account_id, safe="")
        + "/ai/v1/chat/completions"
    )
    payload = {
        "model": model,
        "temperature": temperature,
        "response_format": {"type": "json_object"},
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_content},
        ],
    }
    request = Request(
        endpoint,
        data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {api_token}",
            "Content-Type": "application/json",
            "Accept": "application/json",
        },
        method="POST",
    )
    body = _read_json_response(request, timeout)
    choices = body.get("choices") or []
    if not choices:
        raise ValueError("Cloudflare boş aday yanıtı döndürdü")
    content = choices[0].get("message", {}).get("content")
    if isinstance(content, list):
        content = "".join(
            part.get("text", "") for part in content if isinstance(part, dict)
        )
    if not isinstance(content, str) or not content.strip():
        raise ValueError("Cloudflare boş metin döndürdü")
    return json.loads(content)


def _call_openai_compatible(provider, api_key, system_prompt, user_content, timeout, temperature, schema=None):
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
    # Groq's GPT-OSS models support strict JSON Schema constrained decoding.
    if provider == "groq" and schema and model in {"openai/gpt-oss-120b", "openai/gpt-oss-20b"}:
        payload["response_format"] = {
            "type": "json_schema",
            "json_schema": {"name": "kamupusula_listing", "strict": True, "schema": schema},
        }
    request = Request(endpoint, data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
                      headers={"Authorization": f"Bearer {api_key}",
                               "Content-Type": "application/json", "Accept": "application/json"},
                      method="POST")
    body = _read_json_response(request, timeout)
    content = body["choices"][0]["message"]["content"]
    if not content:
        raise ValueError("Sağlayıcı boş metin döndürdü")
    return json.loads(content)


def generate_json(system_prompt, user_content, timeout=45, temperature=0, schema=None):
    """Try configured providers in order; return (JSON object, provider, safe error)."""
    keys, order = configured_providers()
    if not order:
        return None, None, "Gemini veya Cloudflare Workers AI yapılandırılmamış"
    failures = []
    now = time.monotonic()
    for provider in order:
        if _PROVIDER_COOLDOWNS.get(provider, 0.0) > now:
            failures.append(f"{provider} geçici kota/erişim beklemesinde")
            continue
        try:
            if provider == "gemini":
                data = _call_gemini(keys[provider], system_prompt, user_content,
                                    timeout, temperature, schema=schema)
            elif provider == "cloudflare":
                data = _call_cloudflare(keys[provider], system_prompt, user_content,
                                        timeout, temperature, schema=schema)
            else:
                data = _call_openai_compatible(provider, keys[provider], system_prompt,
                                               user_content, timeout, temperature, schema=schema)
            if not isinstance(data, dict):
                raise ValueError("JSON nesnesi bekleniyordu")
            return data, provider, None
        except (HTTPError, URLError, TimeoutError, KeyError, IndexError,
                TypeError, ValueError, json.JSONDecodeError) as exc:
            failures.append(_safe_error(provider, exc))
            if isinstance(exc, HTTPError) and exc.code == 429:
                retry_after = exc.headers.get("Retry-After") if exc.headers else None
                try:
                    cooldown = max(60, min(900, int(float(retry_after)))) if retry_after else 300
                except (TypeError, ValueError):
                    cooldown = 300
                _PROVIDER_COOLDOWNS[provider] = time.monotonic() + cooldown
            elif isinstance(exc, HTTPError) and exc.code == 403:
                _PROVIDER_COOLDOWNS[provider] = time.monotonic() + 900
        except Exception:
            failures.append(f"{provider} beklenmeyen hata")
    return None, None, "; ".join(failures) or "Yapay zekâ sağlayıcıları yanıt vermedi"
