import asyncio
import re
import json
import os
import urllib.request
import urllib.error
from concurrent.futures import ThreadPoolExecutor, as_completed
from contextlib import asynccontextmanager
from fastapi import BackgroundTasks, FastAPI, Header, HTTPException, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from starlette.middleware.sessions import SessionMiddleware
import hmac
import hashlib
import unicodedata
import uuid
import time
from datetime import datetime, timedelta, timezone
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo
from pathlib import Path
from .db import connect, init_db, USE_POSTGRES
from .curated_seed import seed_curated_listings, LISTINGS, DELTA_SEED_KEY
from .text_cleaning import clean_listing_text
from .eligibility import evaluate_eligibility
from .schemas import (EligibilityProfile, ListingCreate, ListingOut, FavoriteOut,
                      UserProfile, SavedSearchCreate, ApplicationCreate, ReminderCreate)
from .sources.kariyer_kapisi import (
    source_status, checked_at as source_checked_at,
    normalize_public_record, mark_browser_scan_status,
)
from .sources.memurobotu import fetch_memurobotu_announcements, source_status as memurobotu_source_status
from .sources.sbb_kamu_ilan import SOURCE_NAME as SBB_SOURCE_NAME, normalize_sbb_record
from .sources.official import _get_pdf
from .sources.memurjet import SOURCE_NAME as MEMURJET_SOURCE_NAME, fetch_memurjet_announcements, source_status as memurjet_source_status
from .ai_parser import ai_enabled, enrich_candidate, enrich_candidate_with_rules, max_ai_candidates, summarize_notice_detailed
from .summary_queue import summary_queue_stats
from .editorial_articles import assign_editorial_pool_slots, editorial_article_metrics

ADMIN_TOKEN = os.getenv("KAMUPUSULA_ADMIN_TOKEN")
ADMIN_PASSWORD = os.getenv("KAMUPUSULA_ADMIN_PASSWORD")
ADMIN_EMAIL = os.getenv("KAMUPUSULA_ADMIN_EMAIL")
SESSION_SECRET = os.getenv("KAMUPUSULA_SESSION_SECRET") or os.urandom(32).hex()

# User-owned records are identified by a path parameter in this prototype.
# Keep these routes disabled by default so an accidental public deployment
# cannot expose or overwrite another person's data.
DEV_USER_ROUTES_ENABLED = os.getenv("KAMUPUSULA_ENABLE_UNAUTHENTICATED_USER_ROUTES", "false").lower() == "true"


def require_dev_user_routes():
    if not DEV_USER_ROUTES_ENABLED:
        raise HTTPException(503, "Kullanıcı API'si güvenli kimlik doğrulaması kurulana kadar kapalıdır")


def apply_curated_link_corrections(items=None):
    """Synchronize source links and editorial copy for a selected curated batch."""
    changed = 0
    with connect() as db:
        for curated in (LISTINGS if items is None else items):
            row = db.execute(
                "SELECT id FROM listings WHERE institution=? AND title=? LIMIT 1",
                (curated.get("institution"), curated.get("title"))
            ).fetchone()
            if not row:
                continue
            article = curated.get("editorial_article") or {}
            if not isinstance(article, dict):
                article = {}
            article_parts = [str(article.get("intro") or "")]
            for section in article.get("sections") or []:
                if isinstance(section, dict):
                    article_parts.append(str(section.get("heading") or ""))
                    values = section.get("paragraphs") or []
                    article_parts.extend([values] if isinstance(values, str) else [str(value) for value in values])
            word_count = len(" ".join(article_parts).split())
            source_details = curated.get("source_details") or {}
            if USE_POSTGRES:
                from psycopg.types.json import Jsonb
                article_value = Jsonb(article)
                details_value = Jsonb(source_details)
            else:
                article_value = json.dumps(article, ensure_ascii=False)
                details_value = json.dumps(source_details, ensure_ascii=False)
            db.execute(
                """UPDATE listings SET source_url=?,pdf_url=?,source_details=?,
                   editorial_article=?,editorial_article_status=?,editorial_article_word_count=?,
                   seo_title=?,seo_description=?,seo_keywords=? WHERE id=?""",
                (curated.get("source_url"), curated.get("pdf_url"), details_value,
                 article_value, curated.get("editorial_article_status") or "ready", word_count,
                 curated.get("seo_title"), curated.get("seo_description"), curated.get("seo_keywords"),
                 row["id"])
            )
            changed += 1
    if changed:
        print(f"[KamuPusula] Kaynak ve editoryal kayıtları eşitlendi: {changed}.", flush=True)
    return changed


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    seed_default_guide_content()
    # Only the newly researched Kadro Atlası batch is applied to the live database.
    # The older starter set is not replayed against an existing production database.
    delta_items = LISTINGS[-19:]
    seeded = seed_curated_listings(delta_items, DELTA_SEED_KEY)
    corrected_links = apply_curated_link_corrections(delta_items)
    print(f"[KamuPusula] Doğrulanmış başlangıç ilanları: {seeded.get('inserted', 0)} yeni kayıt.")
    print(f"[KamuPusula] Düzeltilen resmî kaynak bağlantısı: {corrected_links}.")
    # Fixed editorial pool assignment is intentionally disabled.
    # Listing details now fall back to listing-specific guidance until source-backed analysis is ready.
    print("[KamuPusula] Sabit makale havuzu devre dışı; kaynak doğrulamalı ilan analizi kullanılacak.")
    print("[KamuPusula] otomatik ilan tarama botları devre dışı.")
    yield


app = FastAPI(title="KamuPusula API", version="0.2.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
    allow_headers=["*"],
    allow_credentials=False,
)
app.add_middleware(SessionMiddleware, secret_key=SESSION_SECRET, session_cookie="kamupusula_admin", max_age=8*60*60, same_site="strict", https_only=True)


def require_admin(request: Request, token: str | None):
    if request.session.get("admin_authenticated") is True:
        return
    if not ADMIN_TOKEN:
        raise HTTPException(503, "Yönetici erişimi yapılandırılmamış")
    if not token or not hmac.compare_digest(token, ADMIN_TOKEN):
        raise HTTPException(401, "Yetkisiz yönetici erişimi")


@app.post("/admin/login")
def admin_login(payload: dict, request: Request):
    if not ADMIN_PASSWORD:
        raise HTTPException(503, "Yönetici parolası sunucuda tanımlanmamış")
    email = str(payload.get("email", "")).strip()
    if ADMIN_EMAIL and not hmac.compare_digest(email.casefold(), ADMIN_EMAIL.strip().casefold()):
        raise HTTPException(401, "E-posta veya parola hatalı")
    password = str(payload.get("password", ""))
    if not hmac.compare_digest(password, ADMIN_PASSWORD):
        raise HTTPException(401, "E-posta veya parola hatalı")
    request.session.clear()
    request.session["admin_authenticated"] = True
    return {"authenticated": True}


@app.get("/admin/session")
def admin_session(request: Request):
    return {"authenticated": request.session.get("admin_authenticated") is True}

@app.get("/admin/ingest/sbb/userscript")
def sbb_userscript(request: Request, x_admin_token: str | None = Header(default=None)):
    require_admin(request, x_admin_token)
    raise HTTPException(410, "SBB ilan aktarım botu kaldırıldı.")
    token = os.getenv("SBB_INGEST_TOKEN") or os.getenv("KARIYER_INGEST_TOKEN")
    if not token:
        raise HTTPException(503, "SBB aktarım anahtarı yapılandırılmamış; SBB_INGEST_TOKEN veya KARIYER_INGEST_TOKEN gerekli")
    script_path = Path(__file__).resolve().parents[1] / "tools" / "sbb-kamu-ilan-kamupusula.user.js"
    try:
        script = script_path.read_text(encoding="utf-8")
    except OSError as exc:
        raise HTTPException(500, "SBB tarayıcı aktarım betiği sunucuda bulunamadı") from exc
    if "PASTE_TOKEN_HERE" not in script:
        raise HTTPException(500, "SBB aktarım betiği şablonu beklenen biçimde değil")
    return {"source": SBB_SOURCE_NAME, "script": script.replace("PASTE_TOKEN_HERE", token),
            "install_url": "https://www.tampermonkey.net/",
            "source_url": "https://kamuilan.sbb.gov.tr"}


@app.get("/admin/ingest/sbb/status")
def sbb_ingest_status(request: Request, x_admin_token: str | None = Header(default=None)):
    require_admin(request, x_admin_token)
    return dict(_SBB_JOB)


@app.get("/admin/ingest/kariyer-kapisi/userscript")
def kariyer_kapisi_userscript(request: Request, x_admin_token: str | None = Header(default=None)):
    require_admin(request, x_admin_token)
    raise HTTPException(410, "Kariyer Kapısı aktarımı kapatıldı. SBB betiğini kullanın.")
    token = os.getenv("KARIYER_INGEST_TOKEN", "")
    if not token:
        raise HTTPException(503, "Tarayıcı aktarım anahtarı yapılandırılmamış")
    script_path = Path(__file__).resolve().parents[2] / "tools" / "kariyer-kapisi-kamupusula.user.js"
    try:
        script = script_path.read_text(encoding="utf-8")
    except OSError as exc:
        raise HTTPException(500, "Tarayıcı aktarım betiği sunucuda bulunamadı") from exc
    if "PASTE_TOKEN_HERE" not in script:
        raise HTTPException(500, "Aktarım betiği şablonu beklenen biçimde değil")
    return {"script": script.replace("PASTE_TOKEN_HERE", token)}


@app.get("/admin/ingest/kariyer-kapisi/apps-script-setup")
def kariyer_kapisi_apps_script_setup(request: Request):
    require_admin(request, None)
    raise HTTPException(410, "Eski kaynak otomasyonu kapatıldı. SBB tarayıcı aktarımını kullanın.")
    token = os.getenv("KARIYER_INGEST_TOKEN", "")
    if not token:
        raise HTTPException(503, "KARIYER_INGEST_TOKEN sunucuda yapılandırılmamış")
    script_path = Path(__file__).resolve().parents[2] / "tools" / "google-apps-script-kariyer-kapisi.gs"
    try:
        script = script_path.read_text(encoding="utf-8")
    except OSError as exc:
        raise HTTPException(500, "Google Apps Script dosyası sunucuda bulunamadı") from exc
    return {
        "script": script,
        "token": token,
        "property_name": "KAMUPUSULA_INGEST_TOKEN",
        "trigger": "6 saatte bir",
    }


@app.post("/contact-messages", status_code=201)
def create_contact_message(payload: dict):
    name = str(payload.get("name") or "").strip()[:120]
    email = str(payload.get("email") or "").strip()
    subject = str(payload.get("subject") or "").strip()[:180]
    message = str(payload.get("message") or "").strip()
    if str(payload.get("consent") or "").casefold() not in {"on", "true", "1"}:
        raise HTTPException(422, "İletişim formunu göndermek için gizlilik onayı gereklidir.")
    if len(email) > 254 or not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
        raise HTTPException(422, "Geçerli bir e-posta adresi zorunludur.")
    if len(message) < 10 or len(message) > 10000:
        raise HTTPException(422, "Mesaj 10-10.000 karakter arasında olmalıdır.")
    now = datetime.now(timezone.utc).isoformat()
    with connect() as db:
        cur = db.execute("INSERT INTO contact_messages(name,email,subject,message,created_at) VALUES(?,?,?,?,?)", (name,email,subject,message,now))
    return {"received": True, "id": cur.lastrowid, "message": "Mesajınız KamuPusula ekibine ulaştı."}


@app.get("/admin/contact-messages")
def admin_contact_messages(request: Request, status: str | None = Query(default=None, pattern="^(new|read)$")):
    require_admin(request, None)
    with connect() as db:
        if status:
            rows = db.execute("SELECT * FROM contact_messages WHERE status=? ORDER BY created_at DESC,id DESC LIMIT 500", (status,)).fetchall()
        else:
            rows = db.execute("SELECT * FROM contact_messages ORDER BY created_at DESC,id DESC LIMIT 500").fetchall()
    return [dict(row) for row in rows]


@app.post("/admin/contact-messages/{message_id}/read")
def mark_contact_message_read(message_id: int, request: Request):
    require_admin(request, None)
    with connect() as db:
        cur = db.execute("UPDATE contact_messages SET status='read',read_at=? WHERE id=?", (datetime.now(timezone.utc).isoformat(),message_id))
    if cur.rowcount == 0:
        raise HTTPException(404, "Mesaj bulunamadı.")
    return {"updated": True}


@app.delete("/admin/contact-messages/{message_id}")
def delete_contact_message(message_id: int, request: Request):
    require_admin(request, None)
    with connect() as db:
        cur = db.execute("DELETE FROM contact_messages WHERE id=?", (message_id,))
    if cur.rowcount == 0:
        raise HTTPException(404, "Mesaj bulunamadı.")
    return {"deleted": True}


def _news_slug(value: str) -> str:
    import re
    value = str(value or "").strip().lower()
    for old, new in (("ı","i"),("ğ","g"),("ü","u"),("ş","s"),("ö","o"),("ç","c")):
        value = value.replace(old, new)
    value = re.sub(r"[^a-z0-9]+", "-", value).strip("-")
    return value[:180] or uuid.uuid4().hex[:12]


def _news_dict(row):
    if not row:
        return None
    item = dict(row)
    item["is_breaking"] = bool(item.get("is_breaking"))
    return item


def _news_payload(payload: dict, existing_id: int | None = None):
    title = str(payload.get("title") or "").strip()
    body = str(payload.get("body") or "").strip()
    if len(title) < 5 or len(title) > 240:
        raise HTTPException(422, "Haber başlığı 5-240 karakter olmalıdır.")
    if not body or len(body) > 100000:
        raise HTTPException(422, "Haber metni boş olamaz ve 100.000 karakteri aşamaz.")
    slug = _news_slug(payload.get("slug") or title)
    with connect() as db:
        row = db.execute("SELECT id FROM news_articles WHERE slug=?", (slug,)).fetchone()
    if row and (existing_id is None or int(row["id"]) != existing_id):
        raise HTTPException(409, "Bu haber bağlantısı zaten kullanılıyor.")
    status = str(payload.get("status") or "draft")
    if status not in {"draft", "published"}:
        raise HTTPException(422, "Haber durumu geçersiz.")
    def safe_url(value, label):
        value = str(value or "").strip()
        if not value:
            return None
        if len(value) > 2000 or not value.startswith(("https://", "http://")):
            raise HTTPException(422, label + " geçerli bir http(s) bağlantısı olmalıdır.")
        return value
    return {
        "title": title, "slug": slug,
        "summary": str(payload.get("summary") or "").strip()[:600],
        "body": body, "category": str(payload.get("category") or "Genel").strip()[:60] or "Genel",
        "image_url": safe_url(payload.get("image_url"), "Görsel adresi"),
        "source_url": safe_url(payload.get("source_url"), "Kaynak adresi"),
        "status": status, "is_breaking": bool(payload.get("is_breaking")),
    }


@app.get("/news")
def public_news(limit: int = Query(default=20, ge=1, le=100), breaking_only: bool = False):
    with connect() as db:
        sql = "SELECT * FROM news_articles WHERE status='published'"
        params = []
        if breaking_only:
            sql += " AND is_breaking=?"
            params.append(True)
        sql += " ORDER BY is_breaking DESC, published_at DESC, id DESC LIMIT ?"
        params.append(limit)
        rows = db.execute(sql, tuple(params)).fetchall()
    return [_news_dict(row) for row in rows]


@app.get("/news/{slug}")
def public_news_detail(slug: str):
    with connect() as db:
        row = db.execute(
            "SELECT * FROM news_articles WHERE slug=? AND status='published'", (slug,)
        ).fetchone()
    if not row:
        raise HTTPException(404, "Haber bulunamadı")
    return _news_dict(row)


@app.get("/admin/news")
def admin_news(request: Request, x_admin_token: str | None = Header(default=None)):
    require_admin(request, x_admin_token)
    with connect() as db:
        rows = db.execute("SELECT * FROM news_articles ORDER BY updated_at DESC, id DESC").fetchall()
    return [_news_dict(row) for row in rows]


@app.post("/admin/news")
def create_news(payload: dict, request: Request, x_admin_token: str | None = Header(default=None)):
    require_admin(request, x_admin_token)
    item = _news_payload(payload)
    now = datetime.now(timezone.utc).isoformat()
    published_at = now if item["status"] == "published" else None
    with connect() as db:
        cur = db.execute("""INSERT INTO news_articles
            (title,slug,summary,body,category,image_url,source_url,status,is_breaking,published_at,created_at,updated_at)
            VALUES(?,?,?,?,?,?,?,?,?,?,?,?)""",
            (item["title"],item["slug"],item["summary"],item["body"],item["category"],
             item["image_url"],item["source_url"],item["status"],item["is_breaking"],
             published_at,now,now))
        row = db.execute("SELECT * FROM news_articles WHERE id=?", (cur.lastrowid,)).fetchone()
    return _news_dict(row)


@app.put("/admin/news/{news_id}")
def update_news(news_id: int, payload: dict, request: Request, x_admin_token: str | None = Header(default=None)):
    require_admin(request, x_admin_token)
    item = _news_payload(payload, news_id)
    now = datetime.now(timezone.utc).isoformat()
    with connect() as db:
        old = db.execute("SELECT * FROM news_articles WHERE id=?", (news_id,)).fetchone()
        if not old:
            raise HTTPException(404, "Haber bulunamadı")
        published_at = old["published_at"]
        if item["status"] == "published" and not published_at:
            published_at = now
        if item["status"] == "draft":
            published_at = None
        db.execute("""UPDATE news_articles SET title=?,slug=?,summary=?,body=?,category=?,
            image_url=?,source_url=?,status=?,is_breaking=?,published_at=?,updated_at=? WHERE id=?""",
            (item["title"],item["slug"],item["summary"],item["body"],item["category"],
             item["image_url"],item["source_url"],item["status"],item["is_breaking"],
             published_at,now,news_id))
        row = db.execute("SELECT * FROM news_articles WHERE id=?", (news_id,)).fetchone()
    return _news_dict(row)


@app.delete("/admin/news/{news_id}")
def delete_news(news_id: int, request: Request, x_admin_token: str | None = Header(default=None)):
    require_admin(request, x_admin_token)
    with connect() as db:
        cur = db.execute("DELETE FROM news_articles WHERE id=?", (news_id,))
    if cur.rowcount == 0:
        raise HTTPException(404, "Haber bulunamadı")
    return {"deleted": True, "id": news_id}

@app.get("/admin/settings/openai-key")
def admin_openai_key_status(request: Request, x_admin_token: str | None = Header(default=None)):
    require_admin(request, x_admin_token)
    from .secret_store import openai_api_key_status
    return openai_api_key_status()


@app.post("/admin/settings/openai-key")
def admin_save_openai_key(payload: dict, request: Request, x_admin_token: str | None = Header(default=None)):
    require_admin(request, x_admin_token)
    api_key = str(payload.get("api_key") or "").strip()
    if len(api_key) < 20 or len(api_key) > 500 or any(ch.isspace() for ch in api_key):
        raise HTTPException(400, "Geçerli bir OpenAI API anahtarı girin.")
    from .secret_store import store_openai_api_key
    store_openai_api_key(api_key)
    return {"configured": True, "source": "panel", "message": "API anahtarı güvenli şekilde kaydedildi."}


@app.delete("/admin/settings/openai-key")
def admin_delete_openai_key(request: Request, x_admin_token: str | None = Header(default=None)):
    require_admin(request, x_admin_token)
    from .secret_store import delete_openai_api_key
    delete_openai_api_key()
    env_key = os.getenv("OPENAI_API_KEY", "").strip()
    return {"configured": bool(env_key), "source": "environment" if env_key else None,
            "message": "Panelde saklanan API anahtarı silindi."}



@app.get("/admin/settings/ai-keys")
def admin_ai_key_status(request: Request, x_admin_token: str | None = Header(default=None)):
    require_admin(request, x_admin_token)
    from .secret_store import provider_api_key_status, cloudflare_credentials_status
    result = {provider: provider_api_key_status(provider) for provider in ("gemini", "groq", "exa")}
    result["cloudflare"] = cloudflare_credentials_status()
    return result


@app.post("/admin/settings/ai-keys/{provider}")
def admin_save_ai_key(provider: str, payload: dict, request: Request, x_admin_token: str | None = Header(default=None)):
    require_admin(request, x_admin_token)
    if provider not in {"gemini", "groq", "exa"}:
        raise HTTPException(404, "Desteklenmeyen yapay zekâ sağlayıcısı.")
    api_key = str(payload.get("api_key") or "").strip()
    if len(api_key) < 20 or len(api_key) > 500 or any(ch.isspace() for ch in api_key):
        raise HTTPException(400, "Geçerli bir API anahtarı girin.")
    from .secret_store import store_provider_api_key
    store_provider_api_key(provider, api_key)
    return {"configured": True, "source": "panel", "message": "API anahtarı şifrelenerek güvenli şekilde kaydedildi."}


@app.delete("/admin/settings/ai-keys/{provider}")
def admin_delete_ai_key(provider: str, request: Request, x_admin_token: str | None = Header(default=None)):
    require_admin(request, x_admin_token)
    if provider not in {"gemini", "groq"}:
        raise HTTPException(404, "Desteklenmeyen yapay zekâ sağlayıcısı.")
    from .secret_store import delete_provider_api_key, provider_api_key_status
    delete_provider_api_key(provider)
    return {**provider_api_key_status(provider), "message": "Panelde saklanan API anahtarı silindi."}


@app.post("/admin/settings/cloudflare")
def admin_save_cloudflare_credentials(payload: dict, request: Request, x_admin_token: str | None = Header(default=None)):
    require_admin(request, x_admin_token)
    account_id = str(payload.get("account_id") or "").strip()
    api_token = str(payload.get("api_token") or "").strip()
    if len(account_id) < 10 or len(account_id) > 100 or any(ch.isspace() for ch in account_id):
        raise HTTPException(400, "Geçerli bir Cloudflare Account ID girin.")
    if len(api_token) < 20 or len(api_token) > 500 or any(ch.isspace() for ch in api_token):
        raise HTTPException(400, "Geçerli bir Cloudflare API Token girin.")
    from .secret_store import store_cloudflare_credentials
    store_cloudflare_credentials(account_id, api_token)
    return {"configured": True, "source": "panel", "message": "Cloudflare bilgileri şifrelenerek güvenli şekilde kaydedildi."}


@app.get("/admin/settings/cloudflare/usage")
def admin_cloudflare_daily_usage(request: Request, x_admin_token: str | None = Header(default=None)):
    """Return account-wide Workers AI Neuron usage for the current UTC day."""
    require_admin(request, x_admin_token)
    from .secret_store import get_cloudflare_credentials
    account_id, api_token = get_cloudflare_credentials()
    if not account_id or not api_token:
        raise HTTPException(400, "Önce Cloudflare Account ID ve API Token bilgilerini kaydedin.")

    now = datetime.now(timezone.utc)
    day = now.date().isoformat()
    start_utc = now.replace(hour=0, minute=0, second=0, microsecond=0).isoformat().replace("+00:00", "Z")
    end_utc = now.isoformat().replace("+00:00", "Z")
    account_literal = json.dumps(account_id)
    query = (
        '{ viewer { accounts(filter: { accountTag: ' + account_literal + ' }) { '
        'aiInferenceAdaptiveGroups(limit: 1000, filter: { datetime_geq: "' + start_utc +
        '", datetime_lt: "' + end_utc + '" }) { count sum { totalNeurons totalInputTokens totalOutputTokens } '
        'dimensions { modelId date requestSource } } } } }'
    )
    payload = json.dumps({"query": query}).encode("utf-8")
    req = urllib.request.Request(
        "https://api.cloudflare.com/client/v4/graphql",
        data=payload,
        headers={"Authorization": "Bearer " + api_token, "Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=20) as response:
            body = json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        # Do not expose upstream response bodies or credentials.
        if exc.code in (401, 403):
            raise HTTPException(403, "Cloudflare Analytics verisine erişilemiyor. API Token'a Account Analytics → Read izni ekleyin.") from exc
        raise HTTPException(502, "Cloudflare kullanım verisi alınamadı (HTTP " + str(exc.code) + ").") from exc
    except Exception as exc:
        raise HTTPException(502, "Cloudflare kullanım verisi alınamadı (" + type(exc).__name__ + ").") from exc

    errors = body.get("errors") or []
    if errors:
        message = " ".join(str(item.get("message", "")) for item in errors if isinstance(item, dict)).lower()
        if any(word in message for word in ("permission", "not authorized", "unauthorized", "forbidden", "access denied")):
            raise HTTPException(403, "Cloudflare Analytics izni eksik. API Token'a Account Analytics → Read izni ekleyin.")
        raise HTTPException(502, "Cloudflare Analytics sorgusu başarısız oldu. Token izinlerini ve hesabı kontrol edin.")
    accounts = ((body.get("data") or {}).get("viewer") or {}).get("accounts") or []
    if not accounts:
        raise HTTPException(502, "Cloudflare hesabı için kullanım verisi bulunamadı.")
    groups = accounts[0].get("aiInferenceAdaptiveGroups") or []
    neurons = 0.0
    requests_count = 0
    input_tokens = 0
    output_tokens = 0
    models = {}
    for group in groups:
        sums = group.get("sum") or {}
        neurons += float(sums.get("totalNeurons") or 0)
        requests_count += int(group.get("count") or 0)
        input_tokens += int(sums.get("totalInputTokens") or 0)
        output_tokens += int(sums.get("totalOutputTokens") or 0)
        model = (group.get("dimensions") or {}).get("modelId") or "Bilinmeyen model"
        models[model] = models.get(model, 0.0) + float(sums.get("totalNeurons") or 0)
    daily_limit = 10000
    used = round(neurons, 2)
    remaining = round(max(0.0, daily_limit - used), 2)
    return {
        "date_utc": day,
        "timezone": "UTC",
        "daily_free_limit_neurons": daily_limit,
        "used_neurons": used,
        "remaining_neurons": remaining,
        "usage_percent": round(min(100.0, used / daily_limit * 100), 1),
        "requests": requests_count,
        "input_tokens": input_tokens,
        "output_tokens": output_tokens,
        "models": [{"model": name, "neurons": round(value, 2)} for name, value in sorted(models.items(), key=lambda item: item[1], reverse=True)],
        "resets_at": "00:00 UTC (günlük kota)",
        "updated_at": now.isoformat(),
    }


@app.post("/admin/settings/cloudflare/test")
def admin_test_cloudflare_connection(request: Request, x_admin_token: str | None = Header(default=None)):
    require_admin(request, x_admin_token)
    from .secret_store import get_cloudflare_credentials
    account_id, api_token = get_cloudflare_credentials()
    if not account_id or not api_token:
        raise HTTPException(400, "Önce Cloudflare Account ID ve API Token bilgilerini kaydedin.")
    try:
        from .ai_providers import _call_cloudflare
        result = _call_cloudflare(
            api_token,
            "Return a compact JSON object only. Do not include explanations.",
            'Return exactly this JSON: {"connection":"ok"}',
            timeout=25,
            temperature=0,
        )
        if not isinstance(result, dict):
            raise ValueError("Cloudflare geçerli JSON yanıtı döndürmedi")
        return {"ok": True, "message": "Cloudflare Workers AI bağlantısı ve model yanıtı başarılı."}
    except Exception as exc:
        # Never return request headers, credentials, or provider response bodies.
        raise HTTPException(502, f"Cloudflare bağlantı testi başarısız ({type(exc).__name__}).") from exc


@app.delete("/admin/settings/cloudflare")
def admin_delete_cloudflare_credentials(request: Request, x_admin_token: str | None = Header(default=None)):
    require_admin(request, x_admin_token)
    from .secret_store import delete_cloudflare_credentials, cloudflare_credentials_status
    delete_cloudflare_credentials()
    return {**cloudflare_credentials_status(), "message": "Panelde saklanan Cloudflare bilgileri silindi."}


@app.post("/admin/logout")
def admin_logout(request: Request):
    request.session.clear()
    return {"logged_out": True}


@app.get("/admin/listings", response_model=list[ListingOut])
def admin_all_listings(request: Request, limit: int = Query(default=500, ge=1, le=5000),
                       x_admin_token: str | None = Header(default=None)):
    require_admin(request, x_admin_token)
    with connect() as db:
        return [listing_dict(row) for row in db.execute(
            "SELECT * FROM listings ORDER BY id DESC LIMIT ?", (limit,)
        ).fetchall()]


@app.put("/admin/listings/{listing_id}", response_model=ListingOut)
def update_listing(listing_id: int, payload: ListingCreate, request: Request, x_admin_token: str | None = Header(default=None)):
    require_admin(request, x_admin_token)
    rules_value = payload.eligibility_rules
    positions_value = payload.positions
    description = clean_listing_text(payload.description)
    pdf_text = ""
    if payload.pdf_url:
        try:
            pdf_text = _get_pdf(str(payload.pdf_url))
        except Exception:
            pdf_text = ""
    summary = summarize_notice(payload.model_dump(), pdf_text or description)
    if USE_POSTGRES:
        from psycopg.types.json import Jsonb
        rules_value = Jsonb(rules_value)
        positions_value = Jsonb(positions_value)
    else:
        rules_value = json.dumps(rules_value, ensure_ascii=False)
        positions_value = json.dumps(positions_value, ensure_ascii=False)
    with connect() as db:
        cur = db.execute("""UPDATE listings SET
            title=?, institution=?, description=?, source_url=?, last_checked_at=?, deadline=?,
            eligibility_rules=?, city=?, institution_type=?, recruitment_type=?, vacancy_count=?,
            application_method=?, pdf_url=?, announcement_start_date=?, application_start_date=?,
            application_end_date=?, positions=?,
            ai_readable_content=CASE WHEN ?<>'' THEN ? ELSE ai_readable_content END
            WHERE id=?""",
            (payload.title, payload.institution, description, str(payload.source_url),
             payload.last_checked_at, payload.deadline, rules_value, payload.city,
             payload.institution_type, payload.recruitment_type, payload.vacancy_count,
             payload.application_method, str(payload.pdf_url) if payload.pdf_url else None,
             payload.announcement_start_date, payload.application_start_date,
             payload.application_end_date, positions_value, summary or "", summary or "", listing_id))
        if cur.rowcount == 0:
            raise HTTPException(404, "İlan bulunamadı")
        return listing_dict(db.execute("SELECT * FROM listings WHERE id=?", (listing_id,)).fetchone())


@app.delete("/admin/data")
def delete_all_internal_data(request: Request, x_admin_token: str | None = Header(default=None)):
    """Reset collected listing data while preserving admin access and user profiles/preferences."""
    require_admin(request, x_admin_token)
    if _MEMUROBOTU_JOB.get("status") == "running" or _MEMUROBOTU_REFRESH_JOB.get("status") == "running":
        raise HTTPException(status_code=409, detail="Tarama veya güncelleme devam ederken veriler silinemez.")
    with connect() as db:
        listing_count = db.execute("SELECT COUNT(*) AS n FROM listings").fetchone()["n"]
        source_count = db.execute("SELECT COUNT(*) AS n FROM listing_sources").fetchone()["n"]
        # Remove listing-dependent user records first for databases whose FKs do not cascade.
        db.execute("DELETE FROM favorites")
        db.execute("DELETE FROM applications")
        db.execute("DELETE FROM reminders WHERE listing_id IS NOT NULL")
        db.execute("DELETE FROM listing_sources")
        db.execute("DELETE FROM listings")
    return {"status":"ok","deleted_listings":listing_count,"deleted_source_links":source_count,
            "message":"İlan verileri temizlendi; kullanıcı profilleri ve kayıtlı aramalar korundu."}


@app.delete("/admin/listings/pending")
def delete_all_pending_listings(request: Request, x_admin_token: str | None = Header(default=None)):
    require_admin(request, x_admin_token)
    with connect() as db:
        cur = db.execute("DELETE FROM listings WHERE status='pending'")
        return {"deleted": cur.rowcount}


@app.delete("/admin/listings/{listing_id}")
def delete_listing(listing_id: int, request: Request, x_admin_token: str | None = Header(default=None)):
    require_admin(request, x_admin_token)
    with connect() as db:
        cur = db.execute("DELETE FROM listings WHERE id=?", (listing_id,))
        if cur.rowcount == 0:
            raise HTTPException(404, "İlan bulunamadı")
    return {"deleted": True, "listing_id": listing_id}


@app.get("/admin/dashboard/stats")
def admin_dashboard_stats(request: Request, x_admin_token: str | None = Header(default=None)):
    """Return exact dashboard counts; profiles are not authenticated accounts."""
    require_admin(request, x_admin_token)
    with connect() as db:
        row = db.execute("""SELECT
            (SELECT COUNT(*) FROM listings) AS total_listings,
            (SELECT COUNT(*) FROM listings WHERE status='pending') AS pending_listings,
            (SELECT COUNT(*) FROM listings WHERE status='approved') AS approved_listings,
            (SELECT COUNT(*) FROM listings WHERE status='rejected') AS rejected_listings,
            (SELECT COUNT(DISTINCT user_id) FROM user_profiles) AS user_profiles
        """).fetchone()
    return {
        "total_listings": row["total_listings"],
        "pending_listings": row["pending_listings"],
        "approved_listings": row["approved_listings"],
        "rejected_listings": row["rejected_listings"],
        "user_profiles": row["user_profiles"],
        "account_registration_available": False,
    }



@app.get("/admin/catalog")
def admin_catalog_list(request: Request, x_admin_token: str | None = Header(default=None)):
    require_admin(request, x_admin_token)
    with connect() as db:
        return [dict(row) for row in db.execute(
            "SELECT * FROM admin_catalog ORDER BY kind,value,id"
        ).fetchall()]


@app.post("/admin/catalog", status_code=201)
def admin_catalog_create(payload: dict, request: Request, x_admin_token: str | None = Header(default=None)):
    require_admin(request, x_admin_token)
    kind = str(payload.get("kind", "")).strip().lower()
    value = str(payload.get("value", "")).strip()
    description = str(payload.get("description", "")).strip()
    if kind not in {"institution", "category", "city", "position", "kpss"}:
        raise HTTPException(422, "Geçersiz katalog türü")
    if not value or len(value) > 180 or len(description) > 500:
        raise HTTPException(422, "Değer zorunludur; açıklama en fazla 500 karakter olabilir")
    with connect() as db:
        try:
            cur = db.execute("INSERT INTO admin_catalog(kind,value,description) VALUES(?,?,?)",
                             (kind, value, description))
        except Exception as exc:
            if "unique" in str(exc).lower() or "duplicate" in str(exc).lower():
                raise HTTPException(409, "Bu değer katalogda zaten var") from exc
            raise
        return dict(db.execute("SELECT * FROM admin_catalog WHERE id=?", (cur.lastrowid,)).fetchone())


@app.put("/admin/catalog/{entry_id}")
def admin_catalog_update(entry_id: int, payload: dict, request: Request, x_admin_token: str | None = Header(default=None)):
    require_admin(request, x_admin_token)
    value = str(payload.get("value", "")).strip()
    description = str(payload.get("description", "")).strip()
    active = bool(payload.get("active", True))
    if not value or len(value) > 180 or len(description) > 500:
        raise HTTPException(422, "Değer zorunludur; açıklama en fazla 500 karakter olabilir")
    with connect() as db:
        cur = db.execute("UPDATE admin_catalog SET value=?,description=?,active=? WHERE id=?",
                         (value, description, active, entry_id))
        if cur.rowcount == 0:
            raise HTTPException(404, "Katalog kaydı bulunamadı")
        return dict(db.execute("SELECT * FROM admin_catalog WHERE id=?", (entry_id,)).fetchone())


@app.delete("/admin/catalog/{entry_id}")
def admin_catalog_delete(entry_id: int, request: Request, x_admin_token: str | None = Header(default=None)):
    require_admin(request, x_admin_token)
    with connect() as db:
        cur = db.execute("DELETE FROM admin_catalog WHERE id=?", (entry_id,))
        if cur.rowcount == 0:
            raise HTTPException(404, "Katalog kaydı bulunamadı")
    return {"deleted": True, "id": entry_id}


DEFAULT_GUIDE_CONTENT = [
    ("term", "KPSS P3", "Lisans düzeyindeki Genel Yetenek–Genel Kültür oturumları üzerinden hesaplanan puan türüdür. Bir ilanın P3 istemesi, adayın diğer puan türleriyle başvurabileceği anlamına gelmez; ilandaki puan türünü ve sınav yılını esas alın."),
    ("term", "KPSS P93", "Ön lisans düzeyindeki adaylar için kullanılan KPSS puan türüdür. Başvuru yapmadan önce ilanın mezuniyet düzeyi, puan türü, asgari puanı ve kabul ettiği sınav yılını birlikte kontrol edin."),
    ("term", "KPSS P94", "Ortaöğretim mezunları için kullanılan KPSS puan türüdür. Her personel alımında P94 şartı bulunmaz; yalnızca ilanda açıkça belirtilen puan türü geçerlidir."),
    ("term", "4/A – Kadrolu personel", "657 sayılı Devlet Memurları Kanunu kapsamındaki memur kadrolarını ifade eder. Atama, derece-kademe, görev ve diğer haklar ilgili mevzuat ile kurumun ilanındaki koşullara göre belirlenir."),
    ("term", "4/B – Sözleşmeli personel", "Kamu kurumlarında sözleşme esasına göre istihdam edilen personel statüsüdür. Sözleşme süresi, ücret, görev yeri, yenileme ve diğer haklar için yürürlükteki mevzuat ve ilanın özel hükümleri dikkate alınır."),
    ("term", "Nitelik kodu", "Bir kadroya başvurmak için gereken mezuniyet alanı, sertifika, ehliyet veya benzeri koşulları tanımlayan koddur. Kodun anlamını mutlaka ilgili ÖSYM tercih kılavuzundan veya kurumun resmî ilanından doğrulayın."),
    ("term", "Asgari KPSS puanı", "Başvuru için gereken en düşük KPSS puanıdır. Bu puanı karşılamak tek başına yerleşme veya mülakata çağrılma garantisi vermez; diğer şartlar ve değerlendirme yöntemi de uygulanır."),
    ("term", "Kadro / pozisyon", "Kurumun duyurduğu görev ve istihdam yerini ifade eder. Kadro unvanı benzer olsa bile görev tanımı, öğrenim şartı, çalışma yeri ve istihdam statüsü farklı olabilir."),
    ("term", "Başvuru dönemi", "İlanda belirtilen başvuru başlangıç ve bitiş tarihleri arasındaki süredir. Saat bilgisi verilmişse son günün saatini de kontrol edin; son başvuruyu son dakikaya bırakmayın."),
    ("term", "KPSS tercih kılavuzu", "ÖSYM tarafından yayımlanan, tercih işlemlerinin kurallarını, kadroları ve özel koşulları açıklayan resmî belgedir. Tercih yaparken kılavuzun ilgili dönem ve sürümünü kullanın."),
    ("faq", "KamuPusula üzerinden doğrudan başvuru yapabilir miyim?", "Hayır. KamuPusula ilanları keşfetmenize, koşulları incelemenize ve son tarihleri takip etmenize yardımcı olur. Başvurunuzu yalnızca ilanda belirtilen kurumun veya ÖSYM'nin resmî başvuru sistemi üzerinden yapın."),
    ("faq", "Bir ilana uygun olup olmadığımı nasıl anlarım?", "Profilinizdeki şehir, eğitim, bölüm ve KPSS bilgilerini tamamlayın. İlan kartındaki uygunluk göstergesi bir ön değerlendirmedir; kesin uygunluk için ilanın tüm genel ve özel şartlarını, mezuniyet ve belge koşullarını kontrol edin."),
    ("faq", "KPSS puanım ilandaki puan türünden farklıysa başvurabilir miyim?", "Genellikle ilanda açıkça istenen puan türü aranır. P3, P93 ve P94 birbirinin yerine kullanılamaz. İstisna olup olmadığını yalnızca ilanın başvuru şartlarından doğrulayın."),
    ("faq", "İlan bilgileri neden değişebilir?", "Kurumlar ilan metnini güncelleyebilir, başvuru tarihlerini değiştirebilir veya duyuruyu iptal edebilir. Başvuru öncesinde ilanın resmî kaynak bağlantısını yeniden açarak güncel metni kontrol edin."),
    ("faq", "Son başvuru tarihini nasıl takip ederim?", "İlanı favorilerinize ekleyin ve cihazınızdaki takvim veya hatırlatıcıları kullanın. Uygulamada gösterilen tarihleri resmî ilanla karşılaştırın; kurumun güncellemesi önceliklidir."),
    ("faq", "İlanda eksik veya hatalı bilgi görürsem ne yapmalıyım?", "İlanın resmî bağlantısını açıp kurum duyurusunu esas alın. KamuPusula'daki bilgiyi uygulama içindeki bildirim/geri bildirim kanalından iletebilirsiniz; eksik alanlar kesin bilgi olarak değerlendirilmemelidir."),
    ("faq", "Başvuru için ücret ödemem gerekiyor mu?", "KamuPusula sizden başvuru ücreti istemez. Bir ilan ödeme talep ediyorsa yalnızca resmî kurum duyurusundaki açıklamayı doğrulayın; kişisel IBAN veya mesaj yoluyla ödeme isteyen şüpheli taleplere itibar etmeyin."),
    ("faq", "Uygunluk yüzdesi kesin sonuç mudur?", "Hayır. Uygunluk göstergesi yalnızca profilinizdeki bilgiler ile ilanda yapılandırılmış alanları karşılaştırır. Belge, yaş, deneyim, güvenlik soruşturması ve diğer özel şartlar tam olarak modellenmemiş olabilir."),
    ("onboarding", "KamuPusula'ya hoş geldiniz", "Kamu personel alımlarını tek yerde takip edin. Profilinizi tamamlayarak eğitim düzeyinizi, bölümünüzü, tercih ettiğiniz şehirleri ve KPSS bilgilerinizi kaydedin. Bu bilgiler ilanları size göre süzmek için kullanılır."),
    ("onboarding", "Eğitim ve bölüm bilgilerinizi ekleyin", "Mezun olduğunuz eğitim düzeyini ve bölümünüzü doğru seçin. İlanlardaki öğrenim şartları ve nitelik kodları farklılık gösterebilir; başvuru öncesinde resmî metni kontrol edin."),
    ("onboarding", "KPSS bilgilerinizi tamamlayın", "Puan türünüzü, sınav yılınızı ve puanınızı girin. P3, P93 ve P94 farklı aday grupları için kullanılır. İlanın istediği puan türü ve sınav yılıyla profilinizi karşılaştırın."),
    ("onboarding", "Şehir ve ilgi alanı tercihlerinizi seçin", "Çalışmak istediğiniz şehirleri ve ilgi duyduğunuz pozisyonları belirleyin. Tercihleriniz ilanları filtrelemenize yardımcı olur; istediğiniz zaman profilinizden güncelleyebilirsiniz."),
    ("onboarding", "Başvuru öncesi son kontrol", "Uygun görünen bir ilanı açıp tüm özel şartları, belgeleri, başvuru yöntemini ve son tarihi okuyun. Başvurunuzu yalnızca resmî kaynak üzerinden tamamlayın. KamuPusula bilgilendirme aracıdır; kurumun ilanı esastır.")
]


def seed_default_guide_content():
    with connect() as db:
        for index, (content_type, title, body) in enumerate(DEFAULT_GUIDE_CONTENT, start=1):
            seed_key = f"guide-v1-{index:02d}"
            exists = db.execute(
                "SELECT id FROM admin_content WHERE seed_key=? LIMIT 1",
                (seed_key,)
            ).fetchone()
            if not exists:
                db.execute(
                    "INSERT INTO admin_content(content_type,title,body,active,seed_key) VALUES(?,?,?,?,?)",
                    (content_type, title, body, True, seed_key)
                )


@app.get("/content")
def public_content(content_type: str | None = Query(default=None)):
    if content_type and content_type not in {"term", "faq", "onboarding"}:
        raise HTTPException(422, "Geçersiz içerik türü")
    with connect() as db:
        if content_type:
            rows = db.execute(
                "SELECT id,content_type,title,body FROM admin_content WHERE active=? AND content_type=? ORDER BY id",
                (True, content_type)
            ).fetchall()
        else:
            rows = db.execute(
                "SELECT id,content_type,title,body FROM admin_content WHERE active=? ORDER BY content_type,id",
                (True,)
            ).fetchall()
        return [dict(row) for row in rows]


@app.get("/admin/content")
def admin_content_list(request: Request, x_admin_token: str | None = Header(default=None)):
    require_admin(request, x_admin_token)
    with connect() as db:
        return [dict(row) for row in db.execute(
            "SELECT * FROM admin_content ORDER BY content_type,title,id"
        ).fetchall()]


@app.post("/admin/content", status_code=201)
def admin_content_create(payload: dict, request: Request, x_admin_token: str | None = Header(default=None)):
    require_admin(request, x_admin_token)
    content_type = str(payload.get("content_type", "")).strip().lower()
    title = str(payload.get("title", "")).strip()
    body = str(payload.get("body", "")).strip()
    if content_type not in {"term", "faq", "onboarding"}:
        raise HTTPException(422, "Geçersiz içerik türü")
    if not title or len(title) > 180 or not body or len(body) > 10000:
        raise HTTPException(422, "Başlık ve içerik zorunludur")
    with connect() as db:
        cur = db.execute("INSERT INTO admin_content(content_type,title,body) VALUES(?,?,?)",
                         (content_type, title, body))
        return dict(db.execute("SELECT * FROM admin_content WHERE id=?", (cur.lastrowid,)).fetchone())


@app.put("/admin/content/{content_id}")
def admin_content_update(content_id: int, payload: dict, request: Request, x_admin_token: str | None = Header(default=None)):
    require_admin(request, x_admin_token)
    title = str(payload.get("title", "")).strip()
    body = str(payload.get("body", "")).strip()
    active = bool(payload.get("active", True))
    if not title or len(title) > 180 or not body or len(body) > 10000:
        raise HTTPException(422, "Başlık ve içerik zorunludur")
    with connect() as db:
        cur = db.execute("UPDATE admin_content SET title=?,body=?,active=?,updated_at=CURRENT_TIMESTAMP WHERE id=?",
                         (title, body, active, content_id))
        if cur.rowcount == 0:
            raise HTTPException(404, "İçerik kaydı bulunamadı")
        return dict(db.execute("SELECT * FROM admin_content WHERE id=?", (content_id,)).fetchone())


@app.delete("/admin/content/{content_id}")
def admin_content_delete(content_id: int, request: Request, x_admin_token: str | None = Header(default=None)):
    require_admin(request, x_admin_token)
    with connect() as db:
        cur = db.execute("DELETE FROM admin_content WHERE id=?", (content_id,))
        if cur.rowcount == 0:
            raise HTTPException(404, "İçerik kaydı bulunamadı")
    return {"deleted": True, "id": content_id}


def _notification_dict(row):
    item = dict(row)
    return item


@app.get("/admin/notifications")
def admin_notifications(request: Request, x_admin_token: str | None = Header(default=None)):
    require_admin(request, x_admin_token)
    with connect() as db:
        rows = db.execute(
            "SELECT * FROM admin_notifications ORDER BY id DESC LIMIT 100"
        ).fetchall()
    return [_notification_dict(row) for row in rows]


@app.post("/admin/notifications", status_code=201)
def create_notification_draft(payload: dict, request: Request,
                               x_admin_token: str | None = Header(default=None)):
    require_admin(request, x_admin_token)
    title = str(payload.get("title", "")).strip()
    body = str(payload.get("body", "")).strip()
    if not title or len(title) > 50 or not body or len(body) > 150:
        raise HTTPException(422, "Bildirim başlığı (1-50) ve metni (1-150) karakter olmalıdır.")
    with connect() as db:
        cur = db.execute(
            "INSERT INTO admin_notifications(title,body,status) VALUES(?,?,'draft')",
            (title, body)
        )
        return _notification_dict(db.execute(
            "SELECT * FROM admin_notifications WHERE id=?", (cur.lastrowid,)
        ).fetchone())


@app.put("/admin/notifications/{notification_id}")
def update_notification_draft(notification_id: int, payload: dict, request: Request,
                               x_admin_token: str | None = Header(default=None)):
    require_admin(request, x_admin_token)
    title = str(payload.get("title", "")).strip()
    body = str(payload.get("body", "")).strip()
    if not title or len(title) > 50 or not body or len(body) > 150:
        raise HTTPException(422, "Bildirim başlığı (1-50) ve metni (1-150) karakter olmalıdır.")
    with connect() as db:
        cur = db.execute(
            "UPDATE admin_notifications SET title=?,body=? WHERE id=? AND status='draft'",
            (title, body, notification_id)
        )
        if cur.rowcount == 0:
            raise HTTPException(404, "Düzenlenebilir taslak bulunamadı.")
        return _notification_dict(db.execute(
            "SELECT * FROM admin_notifications WHERE id=?", (notification_id,)
        ).fetchone())


@app.post("/admin/notifications/{notification_id}/send")
def send_notification_draft(notification_id: int, request: Request,
                             x_admin_token: str | None = Header(default=None)):
    require_admin(request, x_admin_token)
    with connect() as db:
        cur = db.execute(
            "UPDATE admin_notifications SET status='sent',sent_at=CURRENT_TIMESTAMP "
            "WHERE id=? AND status='draft'",
            (notification_id,)
        )
        if cur.rowcount == 0:
            raise HTTPException(404, "Gönderilmeye hazır taslak bulunamadı.")
        row = db.execute(
            "SELECT * FROM admin_notifications WHERE id=?", (notification_id,)
        ).fetchone()
    return {"notification": _notification_dict(row),
            "delivery": "broadcast_polling",
            "message": "Bildirim yayın kuyruğuna alındı. Uygulamalar arka plan kontrolünde alacaktır."}


@app.get("/notifications")
def public_notification_feed(after_id: int = Query(default=0, ge=0),
                             limit: int = Query(default=20, ge=1, le=100)):
    # This feed contains only administrator-approved broadcast messages.
    with connect() as db:
        rows = db.execute(
            "SELECT id,title,body,sent_at FROM admin_notifications "
            "WHERE status='sent' AND id>? ORDER BY id ASC LIMIT ?",
            (after_id, limit)
        ).fetchall()
    return [_notification_dict(row) for row in rows]


@app.get("/admin/users")
def admin_users(request: Request):
    require_admin(request, None)
    with connect() as db:
        rows = db.execute("""SELECT p.user_id,p.city,p.education_level,p.department,
            p.kpss_score_type,p.updated_at,
            (SELECT COUNT(*) FROM favorites f WHERE f.user_id=p.user_id) AS favorites_count,
            (SELECT COUNT(*) FROM applications a WHERE a.user_id=p.user_id) AS applications_count,
            (SELECT COUNT(*) FROM reminders r WHERE r.user_id=p.user_id) AS reminders_count
            FROM user_profiles p ORDER BY p.updated_at DESC LIMIT 500""").fetchall()
        return [dict(row) for row in rows]


def _istanbul_today():
    """Current calendar date in Türkiye; an end date remains active through 23:59:59."""
    return datetime.now(ZoneInfo("Europe/Istanbul")).date().isoformat()


_ACTIVE_DEADLINE_SQL = """(COALESCE(NULLIF(application_end_date,''),NULLIF(deadline,'')) IS NULL
    OR substr(COALESCE(NULLIF(application_end_date,''),NULLIF(deadline,'')),1,10) >= ?)"""


def listing_dict(row, include_source_details=True):
    item = dict(row)
    # Older MemurAlım records included a source attribution sentence in the
    # description. Keep source metadata in its dedicated fields, not in prose.
    if isinstance(item.get("description"), str):
        item["description"] = clean_listing_text(item["description"])
    # Preserve headings and bullet line breaks in the structured AI summary.
    if isinstance(item.get("ai_readable_content"), str):
        summary = clean_listing_text(item["ai_readable_content"].strip())
        # Older AI summaries mixed aggregator badges and source attribution into the notice.
        polluted = (
            re.search(r"resm[iî]\s+ilan\s+sayfası\s*\(\s*pdf\s+kayd", summary, re.I)
            or re.search(r"Kaynak\s*:\s*(?:Kariyer Kapısı|MemurAlım|SBB Kamu İlan)", summary, re.I)
            or re.search(r"\b\d+\s+gün\s+kaldı\b", summary, re.I)
        )
        if polluted:
            summary = ""
        item["ai_readable_content"] = summary
    for json_field, fallback in (("eligibility_rules", {}), ("positions", []), ("ai_evidence", []), ("source_details", {}), ("editorial_article", {})):
        if json_field in {"source_details", "editorial_article"} and not include_source_details:
            item[json_field] = {}
            continue
        raw_value = item.get(json_field) or fallback
        try:
            item[json_field] = json.loads(raw_value) if isinstance(raw_value, str) else raw_value
        except (TypeError, ValueError):
            item[json_field] = fallback
    return item



@app.post("/analytics/track", status_code=202)
def track_website_visit(payload: dict):
    """Record anonymous page views; never store IP addresses or full user-agent strings."""
    path = str(payload.get("path", "/")).split("?", 1)[0].split("#", 1)[0].strip()
    if not path.startswith("/") or path.startswith("//") or len(path) > 300:
        raise HTTPException(422, "Geçersiz sayfa yolu")
    if path.startswith("/admin") or path.startswith("/openapi") or path.startswith("/docs"):
        return {"tracked": False}
    visitor_id = str(payload.get("visitor_id", "")).strip()
    try:
        visitor_id = str(uuid.UUID(visitor_id))
    except (ValueError, TypeError, AttributeError):
        raise HTTPException(422, "Geçersiz ziyaretçi oturumu")
    referrer = str(payload.get("referrer", "")).strip()[:120]
    device = str(payload.get("device", "unknown")).lower()
    if device not in {"mobile", "tablet", "desktop", "unknown"}:
        device = "unknown"
    now = datetime.now(timezone.utc)
    with connect() as db:
        duplicate = db.execute(
            "SELECT id FROM analytics_events WHERE visitor_id=? AND path=? AND created_at>=?",
            (visitor_id, path, now - timedelta(seconds=3))
        ).fetchone()
        if not duplicate:
            db.execute(
                "INSERT INTO analytics_events(visitor_id,path,referrer,device,created_at) VALUES(?,?,?,?,?)",
                (visitor_id, path, referrer, device, now)
            )
    return {"tracked": True}


@app.get("/admin/analytics")
def admin_website_analytics(request: Request, x_admin_token: str | None = Header(default=None)):
    require_admin(request, x_admin_token)
    now = datetime.now(timezone.utc)
    day_ago = now - timedelta(hours=24)
    five_minutes_ago = now - timedelta(minutes=5)
    seven_days_ago = now - timedelta(days=7)
    tz = ZoneInfo("Europe/Istanbul")
    today = datetime.now(tz).date()
    daily_unique_visitors = []
    with connect() as db:
        views = db.execute("SELECT COUNT(*) AS n FROM analytics_events WHERE created_at>=?", (day_ago,)).fetchone()["n"]
        visitors = db.execute("SELECT COUNT(DISTINCT visitor_id) AS n FROM analytics_events WHERE created_at>=?", (day_ago,)).fetchone()["n"]
        active = db.execute("SELECT COUNT(DISTINCT visitor_id) AS n FROM analytics_events WHERE created_at>=?", (five_minutes_ago,)).fetchone()["n"]
        for offset in range(13, -1, -1):
            day = today - timedelta(days=offset)
            start = datetime.combine(day, datetime.min.time(), tzinfo=tz).astimezone(timezone.utc)
            end = datetime.combine(day + timedelta(days=1), datetime.min.time(), tzinfo=tz).astimezone(timezone.utc)
            daily = db.execute(
                "SELECT COUNT(DISTINCT visitor_id) AS visitors,COUNT(*) AS pageviews FROM analytics_events WHERE created_at>=? AND created_at<?",
                (start, end)
            ).fetchone()
            daily_unique_visitors.append({"date": day.isoformat(), "unique_visitors": daily["visitors"], "pageviews": daily["pageviews"]})
        pages = [dict(r) for r in db.execute(
            "SELECT path,COUNT(*) AS views FROM analytics_events WHERE created_at>=? GROUP BY path ORDER BY views DESC,path LIMIT 10",
            (seven_days_ago,)
        ).fetchall()]
        recent = [dict(r) for r in db.execute(
            "SELECT path,referrer,device,created_at FROM analytics_events ORDER BY id DESC LIMIT 100"
        ).fetchall()]
    return {"pageviews_24h": views, "visitors_24h": visitors, "active_visitors": active,
            "daily_unique_visitors": daily_unique_visitors,
            "top_pages_7d": pages, "recent_visits": recent, "updated_at": now.isoformat()}


@app.get("/admin", include_in_schema=False)
def admin_dashboard():
    return FileResponse(Path(__file__).with_name("admin.html"))


@app.get("/admin/memurobotu-components", include_in_schema=False)
def memurobotu_components():
    return FileResponse(Path(__file__).with_name("memurobotu_components.html"))


@app.get("/sources")
def public_sources():
    state = memurjet_source_status()
    status = state.get("status") or "idle"
    label = {"idle":"Taramaya hazır","completed":"Son tarama tamamlandı",
             "partial":"Son tarama kısmi tamamlandı","failed":"Son tarama başarısız"}.get(status,status)
    return [{
        "name": MEMURJET_SOURCE_NAME,
        "url": "https://www.memurjet.com/is-ilanlari",
        "mode": "Herkese açık ilan kartları ve PDF dışı detaylar · yönetici onaylı aktarım",
        "last_result": label,
        "last_checked_at": state.get("checked_at"),
        "candidates_found": state.get("found", 0),
        "error": " | ".join(state.get("errors") or []) or None,
    }]


@app.get("/health")
def health():
    return {
        "status": "ok",
        "service": "kamupusula-api",
        "automatic_source_scan_enabled": os.getenv("KAMUPUSULA_AUTO_SCAN_ENABLED", "false").lower() == "true",
        "scan_interval_seconds": max(3600, int(os.getenv("KAMUPUSULA_SCAN_INTERVAL_SECONDS", "3600"))),
    }


@app.get("/public/editorial-articles")
def public_editorial_articles():
    """Expose only public, listing-specific editorial copy for static SEO rendering."""
    with connect() as db:
        rows = db.execute(
            f"""SELECT id,editorial_article,editorial_article_status,
                       editorial_article_word_count,seo_title,seo_description,seo_keywords
                FROM listings
                WHERE status='approved' AND {_ACTIVE_DEADLINE_SQL}
                ORDER BY id DESC LIMIT 500""",
            (_istanbul_today(),)
        ).fetchall()
    result = []
    for row in rows:
        item = dict(row)
        raw = item.get("editorial_article") or {}
        try:
            article = json.loads(raw) if isinstance(raw, str) else raw
        except (TypeError, ValueError):
            article = {}
        if not isinstance(article, dict):
            article = {}
        if article:
            result.append({
                "id": item["id"],
                "editorial_article": article,
                "editorial_article_status": item.get("editorial_article_status"),
                "editorial_article_word_count": item.get("editorial_article_word_count"),
                "seo_title": item.get("seo_title"),
                "seo_description": item.get("seo_description"),
                "seo_keywords": item.get("seo_keywords"),
            })
    return result


@app.get("/listings", response_model=list[ListingOut])
def list_listings(
    q: str | None = Query(default=None, max_length=120),
    institution: str | None = Query(default=None, max_length=180),
    city: str | None = Query(default=None, max_length=100),
    institution_type: str | None = Query(default=None, max_length=100),
    recruitment_type: str | None = Query(default=None, max_length=80),
):
    """Filter approved notices by text, city, institution and recruitment type."""
    sql = f"SELECT * FROM listings WHERE status='approved' AND {_ACTIVE_DEADLINE_SQL}"
    args: list[str] = [_istanbul_today()]
    for column, value in (("institution", institution), ("city", city),
                          ("institution_type", institution_type), ("recruitment_type", recruitment_type)):
        if value:
            sql += f" AND {column} LIKE ?"
            args.append(f"%{value}%")
    if q:
        sql += " AND (title LIKE ? OR description LIKE ? OR institution LIKE ?)"
        args.extend([f"%{q}%", f"%{q}%", f"%{q}%"])
    sql += """ ORDER BY CASE WHEN announcement_start_date IS NULL OR TRIM(announcement_start_date)='' THEN 1 ELSE 0 END ASC, announcement_start_date DESC, id DESC LIMIT 200"""
    with connect() as db:
        rows = db.execute(sql, args).fetchall()
        items = [listing_dict(row, include_source_details=False) for row in rows]
        # Listing cards need only a few short evidence excerpts; full evidence is served by /listings/{id}.
        for item in items:
            evidence=item.get("ai_evidence") if isinstance(item.get("ai_evidence"),list) else []
            item["ai_evidence"]=[{
                "field":str(entry.get("field") or ""),
                "quote":str(entry.get("quote") or "")[:240],
                "source_url":str(entry.get("source_url") or ""),
            } for entry in evidence[:3] if isinstance(entry,dict)]
        ids = [item["id"] for item in items]
        sources_by_listing = {}
        if ids:
            placeholders = ",".join("?" for _ in ids)
            source_rows = db.execute(
                f"""SELECT listing_id,source_url,source_name,last_checked_at FROM listing_ai_sources
                    WHERE listing_id IN ({placeholders}) AND source_name NOT IN ('Web araması adayı','Groq web araması adayı')
                    UNION SELECT listing_id,source_url,source_name,last_checked_at FROM listing_sources
                    WHERE listing_id IN ({placeholders})""",
                (*ids, *ids)
            ).fetchall()
            for source in source_rows:
                url = str(source["source_url"] or "")
                parsed = urlsplit(url)
                host = (parsed.hostname or "").lower().rstrip(".")
                official = parsed.scheme == "https" and any(
                    host == suffix or host.endswith("." + suffix)
                    for suffix in ("gov.tr", "edu.tr", "bel.tr", "k12.tr")
                )
                if official:
                    sources_by_listing.setdefault(source["listing_id"], []).append(dict(source))
        for item in items:
            primary_url = item.get("source_url")
            official_sources = sources_by_listing.get(item["id"], [])
            links = [{key: source[key] for key in ("source_url","source_name","last_checked_at")}
                     for source in official_sources]
            seen = {link["source_url"] for link in links}
            primary_host = (urlsplit(str(primary_url or "")).hostname or "").lower().rstrip(".")
            if primary_url and primary_url not in seen and not (
                (primary_host == "memuralim.com.tr" or primary_host.endswith(".memuralim.com.tr")) and links
            ):
                links.append({"source_url": primary_url, "source_name": item.get("source_name") or "Kaynak",
                              "last_checked_at": item.get("last_checked_at")})
            item["source_links"] = links
        return items

@app.get("/listings/{listing_id}", response_model=ListingOut)
def get_listing_detail(listing_id: int):
    """Return one approved listing with its full AI evidence and official source links."""
    with connect() as db:
        row=db.execute("SELECT * FROM listings WHERE id=? AND status='approved'",(listing_id,)).fetchone()
        if row is None:
            raise HTTPException(404,"Yayımlanmış ilan bulunamadı")
        item=listing_dict(row)
        source_rows=db.execute("""SELECT source_url,source_name,last_checked_at FROM listing_ai_sources
            WHERE listing_id=? AND source_name <> 'Web araması adayı'
            UNION SELECT source_url,source_name,last_checked_at FROM listing_sources WHERE listing_id=?""",
            (listing_id,listing_id)).fetchall()
        links=[]
        seen=set()
        for source in source_rows:
            url=str(source["source_url"] or "")
            parsed=urlsplit(url)
            host=(parsed.hostname or "").lower().rstrip(".")
            official=parsed.scheme=="https" and any(
                host==suffix or host.endswith("."+suffix)
                for suffix in ("gov.tr","edu.tr","bel.tr","k12.tr")
            )
            if official and url not in seen:
                seen.add(url)
                links.append(dict(source))
        primary=item.get("source_url")
        primary_host=(urlsplit(str(primary or "")).hostname or "").lower().rstrip(".")
        if primary and primary not in seen and not (
            (primary_host=="memuralim.com.tr" or primary_host.endswith(".memuralim.com.tr")) and links
        ):
            links.append({"source_url":primary,"source_name":item.get("source_name") or "Kaynak",
                          "last_checked_at":item.get("last_checked_at")})
        item["source_links"]=links
        return item



def _comment_normalize(value: str) -> str:
    value = str(value or "").casefold().translate(str.maketrans({"ı":"i","ğ":"g","ü":"u","ş":"s","ö":"o","ç":"c"}))
    value = unicodedata.normalize("NFKD", value)
    value = "".join(ch for ch in value if not unicodedata.combining(ch))
    return re.sub(r"[^a-z0-9]+", " ", value).strip()


_COMMENT_FLAG_TERMS = {
    "amk", "aq", "mk", "siktir", "sikeyim", "sikik", "sik", "orospu",
    "pic", "yavsak", "pezevenk", "kahpe", "serefsiz",
    "gerizekali", "salak", "aptal", "haysiyetsiz", "ibne", "got",
    "bok", "fuck", "shit", "bitch", "asshole", "motherfucker",
}


def _comment_moderation_reasons(body: str) -> list[str]:
    normalized = _comment_normalize(body)
    words = set(normalized.split())
    reasons = []
    if words & _COMMENT_FLAG_TERMS:
        reasons.append("Küfür, hakaret veya argo ifade kontrolü")
    if len(re.findall(r"https?://|www\.", body, re.I)) > 0:
        reasons.append("Bağlantı içeren yorum")
    letters = [ch for ch in body if ch.isalpha()]
    if len(letters) >= 20 and sum(ch.isupper() for ch in letters) / len(letters) > 0.72:
        reasons.append("Aşırı büyük harf kullanımı")
    if re.search(r"(.)\1{7,}", body, re.I):
        reasons.append("Tekrarlanan karakter / olası spam")
    return reasons


@app.get("/listings/{listing_id}/comments")
def public_listing_comments(listing_id: int, limit: int = Query(default=50, ge=1, le=100)):
    with connect() as db:
        listing = db.execute("SELECT id FROM listings WHERE id=? AND status='approved'", (listing_id,)).fetchone()
        if not listing:
            raise HTTPException(404, "Yayımlanmış ilan bulunamadı")
        rows = db.execute("""SELECT id,listing_id,author_name,body,created_at
            FROM listing_comments WHERE listing_id=? AND status='published'
            ORDER BY created_at DESC,id DESC LIMIT ?""", (listing_id, limit)).fetchall()
        total = db.execute("SELECT COUNT(*) AS n FROM listing_comments WHERE listing_id=? AND status='published'", (listing_id,)).fetchone()
    return {"comments": [dict(row) for row in rows], "total": int(total["n"] or 0)}


@app.post("/listings/{listing_id}/comments", status_code=201)
def create_listing_comment(listing_id: int, payload: dict, request: Request):
    # The invisible website field is a honeypot for simple automated form spam.
    if str(payload.get("website") or "").strip():
        return {"received": True, "status": "pending", "message": "Yorumunuz alındı."}
    name = re.sub(r"\s+", " ", str(payload.get("name") or "").strip())
    body = re.sub(r"\r\n?", "\n", str(payload.get("body") or "")).strip()
    if len(name) < 2 or len(name) > 40:
        raise HTTPException(422, "İsim 2-40 karakter arasında olmalıdır.")
    if len(body) < 5 or len(body) > 1200:
        raise HTTPException(422, "Yorum 5-1.200 karakter arasında olmalıdır.")
    try:
        started = float(payload.get("form_started_at") or 0) / 1000
    except (TypeError, ValueError):
        started = 0
    elapsed = time.time() - started
    if not started or elapsed < 2.5 or elapsed > 7200:
        raise HTTPException(400, "Yorum gönderimi doğrulanamadı. Sayfayı yenileyip tekrar deneyin.")
    with connect() as db:
        listing = db.execute("SELECT id FROM listings WHERE id=? AND status='approved'", (listing_id,)).fetchone()
        if not listing:
            raise HTTPException(404, "Yayımlanmış ilan bulunamadı")
        ip = request.client.host if request.client else "unknown"
        salt = os.getenv("KAMUPUSULA_COMMENT_SALT") or ADMIN_TOKEN or SESSION_SECRET
        ip_hash = hashlib.sha256((salt + "|" + ip).encode("utf-8")).hexdigest()
        now_dt = datetime.now(timezone.utc)
        now = now_dt.isoformat()
        ten_minutes = (now_dt - timedelta(minutes=10)).isoformat()
        one_day = (now_dt - timedelta(days=1)).isoformat()
        recent = db.execute("SELECT COUNT(*) AS n FROM listing_comments WHERE ip_hash=? AND created_at>?",
                            (ip_hash, ten_minutes)).fetchone()
        daily = db.execute("SELECT COUNT(*) AS n FROM listing_comments WHERE ip_hash=? AND created_at>?",
                           (ip_hash, one_day)).fetchone()
        if int(recent["n"] or 0) >= 3 or int(daily["n"] or 0) >= 8:
            raise HTTPException(429, "Çok sık yorum gönderiyorsunuz. Bir süre sonra tekrar deneyin.")
        normalized = _comment_normalize(body)
        duplicate = db.execute("""SELECT id FROM listing_comments
            WHERE listing_id=? AND ip_hash=? AND created_at>? AND lower(body)=lower(?) LIMIT 1""",
            (listing_id, ip_hash, one_day, body)).fetchone()
        if duplicate:
            raise HTTPException(409, "Aynı yorumu tekrar gönderemezsiniz.")
        reasons = _comment_moderation_reasons(body)
        status = "pending" if reasons else "published"
        cur = db.execute("""INSERT INTO listing_comments
            (listing_id,author_name,body,status,moderation_reason,ip_hash,created_at,published_at)
            VALUES(?,?,?,?,?,?,?,?)""",
            (listing_id, name, body, status, "; ".join(reasons) if reasons else None,
             ip_hash, now, now if status == "published" else None))
    return {"received": True, "id": cur.lastrowid, "status": status,
            "message": "Yorumunuz yönetici onayına gönderildi." if status == "pending" else "Yorumunuz yayımlandı."}


@app.get("/admin/comments")
def admin_listing_comments(request: Request, status: str | None = Query(default=None, pattern="^(pending|published|rejected)$")):
    require_admin(request, None)
    with connect() as db:
        sql = """SELECT c.id,c.listing_id,c.author_name,c.body,c.status,c.moderation_reason,c.created_at,
            l.title AS listing_title FROM listing_comments c
            LEFT JOIN listings l ON l.id=c.listing_id"""
        params = []
        if status:
            sql += " WHERE c.status=?"
            params.append(status)
        sql += " ORDER BY CASE WHEN c.status='pending' THEN 0 ELSE 1 END,c.created_at DESC,c.id DESC LIMIT 500"
        rows = db.execute(sql, tuple(params)).fetchall()
        counts = db.execute("""SELECT
            SUM(CASE WHEN status='pending' THEN 1 ELSE 0 END) AS pending,
            SUM(CASE WHEN status='published' THEN 1 ELSE 0 END) AS published,
            SUM(CASE WHEN status='rejected' THEN 1 ELSE 0 END) AS rejected
            FROM listing_comments""").fetchone()
    return {"comments": [dict(row) for row in rows],
            "counts": {key: int(counts[key] or 0) for key in ("pending","published","rejected")}}


@app.post("/admin/comments/{comment_id}/decision")
def decide_listing_comment(comment_id: int, payload: dict, request: Request):
    require_admin(request, None)
    status = str(payload.get("status") or "").strip()
    if status not in {"published", "rejected"}:
        raise HTTPException(422, "Yorum durumu published veya rejected olmalıdır.")
    now = datetime.now(timezone.utc).isoformat()
    with connect() as db:
        cur = db.execute("""UPDATE listing_comments SET status=?,published_at=?
            WHERE id=? AND status='pending'""",
            (status, now if status == "published" else None, comment_id))
    if cur.rowcount == 0:
        raise HTTPException(404, "Bekleyen yorum bulunamadı.")
    return {"updated": True, "status": status}


@app.delete("/admin/comments/{comment_id}")
def delete_listing_comment(comment_id: int, request: Request):
    require_admin(request, None)
    with connect() as db:
        cur = db.execute("DELETE FROM listing_comments WHERE id=?", (comment_id,))
    if cur.rowcount == 0:
        raise HTTPException(404, "Yorum bulunamadı.")
    return {"deleted": True}


@app.post("/listings/{listing_id}/eligibility")
def check_listing_eligibility(listing_id: int, profile: EligibilityProfile):
    # Profile data is used only for this request and is never written to the database.
    with connect() as db:
        row = db.execute(
            "SELECT eligibility_rules FROM listings WHERE id=? AND status='approved'",
            (listing_id,),
        ).fetchone()
    if row is None:
        raise HTTPException(404, "Yayımlanmış ilan bulunamadı")
    raw_rules = row["eligibility_rules"] or {}
    if isinstance(raw_rules, str):
        try:
            rules = json.loads(raw_rules)
        except (TypeError, ValueError):
            rules = {}
    else:
        rules = raw_rules if isinstance(raw_rules, dict) else {}
    return evaluate_eligibility(profile.model_dump(), rules)


@app.post("/admin/listings", response_model=ListingOut, status_code=201)
def submit_listing(payload: ListingCreate, request: Request, x_admin_token: str | None = Header(default=None)):
    require_admin(request, x_admin_token)
    rules_value = payload.eligibility_rules
    positions_value = payload.positions
    description = clean_listing_text(payload.description)
    pdf_text = ""
    if payload.pdf_url:
        try:
            pdf_text = _get_pdf(str(payload.pdf_url))
        except Exception:
            pdf_text = ""
    summary = summarize_notice(payload.model_dump(), pdf_text or description)
    if USE_POSTGRES:
        from psycopg.types.json import Jsonb
        rules_value = Jsonb(rules_value)
        positions_value = Jsonb(positions_value)
    else:
        rules_value = json.dumps(rules_value, ensure_ascii=False)
        positions_value = json.dumps(positions_value, ensure_ascii=False)
    with connect() as db:
        cur = db.execute(
            """INSERT INTO listings
            (title,institution,description,source_url,last_checked_at,deadline,status,eligibility_rules,
             city,institution_type,recruitment_type,vacancy_count,application_method,pdf_url,
             announcement_start_date,application_start_date,application_end_date,positions,ai_readable_content)
            VALUES(?,?,?,?,?,?,'approved',?,?,?,?,?,?,?,?,?,?,?,?)""",
            (payload.title, payload.institution, description, str(payload.source_url),
             payload.last_checked_at, payload.deadline, rules_value,
             payload.city, payload.institution_type, payload.recruitment_type, payload.vacancy_count,
             payload.application_method, str(payload.pdf_url) if payload.pdf_url else None,
             payload.announcement_start_date, payload.application_start_date,
             payload.application_end_date, positions_value, summary),
        )
        row = db.execute("SELECT * FROM listings WHERE id=?", (cur.lastrowid,)).fetchone()
        return listing_dict(row)


@app.get("/admin/listings/pending", response_model=list[ListingOut])
def pending_listings(request: Request, x_admin_token: str | None = Header(default=None)):
    require_admin(request, x_admin_token)
    with connect() as db:
        return [listing_dict(row) for row in db.execute(
            "SELECT * FROM listings WHERE status='pending' ORDER BY id DESC"
        ).fetchall()]


@app.post("/admin/listings/publish-all")
def publish_all_pending_listings(request: Request, x_admin_token: str | None = Header(default=None)):
    """Publish every pending listing; rejected listings remain rejected."""
    require_admin(request, x_admin_token)
    with connect() as db:
        cur = db.execute("UPDATE listings SET status='approved' WHERE status='pending'")
        return {"published": cur.rowcount,
                "message": "Bekleyen ilanlar yayına alındı; reddedilen ilanlar değiştirilmedi."}


@app.post("/admin/listings/{listing_id}/decision", response_model=ListingOut)
def decide_listing(listing_id: int, request: Request, decision: str = Query(pattern="^(approved|rejected)$"), x_admin_token: str | None = Header(default=None)):
    require_admin(request, x_admin_token)
    with connect() as db:
        cur = db.execute("UPDATE listings SET status=? WHERE id=? AND status='pending'", (decision, listing_id))
        if cur.rowcount == 0:
            raise HTTPException(404, "Bekleyen ilan bulunamadı")
        return listing_dict(db.execute("SELECT * FROM listings WHERE id=?", (listing_id,)).fetchone())


@app.post("/admin/listings/{listing_id}/status", response_model=ListingOut)
def set_listing_status(listing_id: int, request: Request, status: str = Query(pattern="^(pending|approved|rejected)$"), x_admin_token: str | None = Header(default=None)):
    """Allow an administrator to move an existing listing between review states."""
    require_admin(request, x_admin_token)
    with connect() as db:
        cur = db.execute("UPDATE listings SET status=? WHERE id=?", (status, listing_id))
        if cur.rowcount == 0:
            raise HTTPException(404, "İlan bulunamadı")
        return listing_dict(db.execute("SELECT * FROM listings WHERE id=?", (listing_id,)).fetchone())


def _identity_text(value: str) -> str:
    import re
    import unicodedata
    value = unicodedata.normalize("NFKD", value.casefold())
    value = "".join(ch for ch in value if not unicodedata.combining(ch))
    value = re.sub(r"[^a-z0-9]+", " ", value)
    return " ".join(value.split())


def _find_duplicate(db, item):
    from difflib import SequenceMatcher
    # Match both the stable MemurAlım detail URL and the external application URL.
    # Rejected records are included deliberately: rescanning must never recreate them as pending.
    candidate_urls = list(dict.fromkeys(
        value for value in (item.get("source_reference_url"), item.get("source_url")) if value
    ))
    for candidate_url in candidate_urls:
        exact = db.execute("""SELECT l.id,l.title,l.institution,l.source_url,l.source_name
            FROM listings l LEFT JOIN listing_sources s ON s.listing_id=l.id
            WHERE l.source_url=? OR s.source_url=? LIMIT 1""",
            (candidate_url,candidate_url)).fetchone()
        if exact:
            return exact
    title = _identity_text(item["title"])
    institution = _identity_text(item["institution"])
    unknown_institution = " ".join(institution.split()) in {
        _identity_text("İlan sahibi kurum incelemede doğrulanacak"),
        _identity_text("Kurum bilgisi Kariyer Kapısı kaydında belirtilmemiş"),
        _identity_text("MemurAlım – Tüm kamu personel ilanları"),
    }
    if unknown_institution:
        return None
    import re
    from datetime import date

    def as_date(value):
        try:
            return date.fromisoformat(str(value or "")[:10])
        except (TypeError, ValueError):
            return None

    candidate_years = set(re.findall(r"\b20\d{2}\b", title))
    candidate_date = as_date(item.get("announcement_start_date"))
    candidate_deadline = as_date(item.get("application_end_date") or item.get("deadline"))
    candidate_city = _identity_text(item.get("city") or "")
    rows = db.execute("""SELECT id,title,institution,source_url,source_name,
        announcement_start_date,application_end_date,deadline,city
        FROM listings""").fetchall()
    matches = []
    for row in rows:
        old_title = _identity_text(row["title"])
        old_institution = _identity_text(row["institution"])
        same_institution = institution == old_institution or (
            institution and old_institution and
            (len(institution) >= 6 and len(old_institution) >= 6) and
            (institution in old_institution or old_institution in institution)
        )
        if not same_institution:
            continue

        # Different recruitment years, publication periods, deadlines or cities
        # are strong signs that similar titles refer to separate competitions.
        old_years = set(re.findall(r"\b20\d{2}\b", old_title))
        if candidate_years and old_years and candidate_years != old_years:
            continue
        old_date = as_date(row["announcement_start_date"])
        if candidate_date and old_date and abs((candidate_date - old_date).days) > 60:
            continue
        old_deadline = as_date(row["application_end_date"] or row["deadline"])
        if candidate_deadline and old_deadline and abs((candidate_deadline - old_deadline).days) > 60:
            continue
        old_city = _identity_text(row["city"] or "")
        if candidate_city and old_city and candidate_city != old_city:
            continue

        similarity = SequenceMatcher(None, title, old_title).ratio()
        left_tokens, right_tokens = set(title.split()), set(old_title.split())
        token_overlap = len(left_tokens & right_tokens) / max(1, min(len(left_tokens), len(right_tokens)))
        if similarity >= 0.84 or (len(left_tokens) >= 3 and token_overlap >= 0.82):
            matches.append((max(similarity, token_overlap), row))
    if matches:
        return max(matches, key=lambda match: match[0])[1]
    return None


def _sanitize_candidate_facts(item):
    """Discard contradictory dates and guessed application links before persistence."""
    from datetime import date
    def as_date(value):
        try:
            return date.fromisoformat(str(value or "")[:10])
        except (TypeError, ValueError):
            return None
    for field in ("announcement_start_date", "application_start_date", "application_end_date", "deadline"):
        if item.get(field) and as_date(item.get(field)) is None:
            item[field] = None
            item[f"_invalid_{field}"] = True
    published = as_date(item.get("announcement_start_date"))
    end = as_date(item.get("application_end_date") or item.get("deadline"))
    start = as_date(item.get("application_start_date"))
    # A future publication date can be explicitly scheduled by the publisher.
    # Keep it; only impossible chronology against the application deadline is rejected.
    if published and end and published > end:
        item["_invalid_announcement_start_date"] = True
        item["announcement_start_date"] = None
    if start and end and start > end:
        item["_invalid_application_start_date"] = True
        item["application_start_date"] = None
    if item.get("application_end_date"):
        item["deadline"] = item["application_end_date"]
        item.pop("_invalid_deadline", None)
    if item.get("_invalid_announcement_start_date"):
        item["announcement_start_date"] = None
    method = str(item.get("application_method") or "").strip()
    if method:
        from urllib.parse import urlparse
        parsed = urlparse(method)
        host = (parsed.hostname or "").lower()
        if (parsed.scheme not in ("http", "https") or not host or host.endswith("memuralim.com.tr") or host == "kamuilan.sbb.gov.tr"):
            item["application_method"] = None


def _add_official_source_links(db, listing_id, item, checked):
    details = item.get("source_details") or {}
    links = list(details.get("official_links") or []) if isinstance(details, dict) else []
    if item.get("official_url"):
        links.insert(0, {"url":item.get("official_url"),
                         "label":item.get("official_source_name") or "Resmî kurum kaynağı"})
    seen = set()
    for link in links:
        if not isinstance(link, dict):
            continue
        url = str(link.get("url") or "").strip()
        if not url.startswith("https://") or url == item.get("source_url") or url in seen:
            continue
        seen.add(url)
        name = str(link.get("label") or "Resmî kurum kaynağı").strip()[:180]
        db.execute("""INSERT INTO listing_sources
            (listing_id,source_url,source_name,last_checked_at) VALUES(?,?,?,?)
            ON CONFLICT DO NOTHING""",
            (listing_id,url,name or "Resmî kurum kaynağı",item.get("last_checked_at") or checked))


def _ingest_candidates(candidates, source_label, progress_callback=None, force_summary_refresh=False, auto_publish=False):
    # Apply idempotent schema upgrades before any candidate is written.
    init_db()
    inserted = 0
    inserted_titles = []
    linked = 0
    skipped = 0
    duplicates = 0
    refreshed_existing = 0
    failed = 0
    failure_samples = []
    ai_enriched = 0
    ai_attempted = 0
    ai_limit = max_ai_candidates()
    # Clean all imported source text before AI enrichment or persistence.
    for candidate in candidates:
        _sanitize_candidate_facts(candidate)
        candidate["description"] = clean_listing_text(candidate.get("description") or "")
        if isinstance(candidate.get("ai_readable_content"), str):
            candidate["ai_readable_content"] = clean_listing_text(candidate["ai_readable_content"])
    # Public listing facts are extracted from source text only; no AI guesses are persisted.
    for item in candidates:
        _sanitize_candidate_facts(item)
    # Always run the local deterministic parser; this path needs no API key or network.
    rule_based_attempted = 0
    rule_based_enriched = 0
    for item in candidates:
        rule_based_attempted += 1
        try:
            if enrich_candidate_with_rules(item):
                rule_based_enriched += 1
        except Exception:
            # A malformed notice must not interrupt the source ingestion batch.
            continue
    for item in candidates:
        _sanitize_candidate_facts(item)
    summary_attempted = 0
    summary_created = 0
    summary_failed = 0
    summary_skipped_no_pdf = 0
    summary_failure_reasons = {}
    if ai_enabled() and candidates:
        if force_summary_refresh:
            # The explicit PDF-summary action must regenerate existing summaries too.
            # _detail() places extracted PDF text in description and sets pdf_url only
            # when a real PDF was found on the source page.
            pending_summaries = [
                item for item in candidates
                if (item.get("pdf_url") or item.get("summary_source") == "official_html")
                and len(str(item.get("description") or "").strip()) >= 120
            ]
            summary_skipped_no_pdf = sum(
                1 for item in candidates
                if not (item.get("pdf_url") or item.get("summary_source") == "official_html")
                or len(str(item.get("description") or "").strip()) < 120
            )
        else:
            # Normal source refresh avoids charging for unchanged listings.
            with connect() as db:
                existing = db.execute("""SELECT l.source_url,s.source_url AS reference_url
                    FROM listings l LEFT JOIN listing_sources s ON s.listing_id=l.id
                    WHERE COALESCE(l.ai_readable_content,'')<>''""").fetchall()
            summarized_urls = {
                str(value) for row in existing for value in (row["source_url"], row["reference_url"])
                if value
            }
            pending_summaries = [
                item for item in candidates
                if not item.get("ai_readable_content")
                and item.get("source_url") not in summarized_urls
                and item.get("source_reference_url") not in summarized_urls
            ]
        summary_attempted = len(pending_summaries)
        with ThreadPoolExecutor(max_workers=3) as pool:
            futures = {
                pool.submit(summarize_notice_detailed, item, item.get("description") or ""): item
                for item in pending_summaries
            }
            for future in as_completed(futures):
                item = futures[future]
                try:
                    summary, error = future.result()
                    if summary:
                        source_label = ("Resmî PDF" if item.get("pdf_url") or item.get("summary_source") == "pdf"
                                        else "Resmî kurum ilan sayfası")
                        item["ai_readable_content"] = f"Kaynak: {source_label}\n\n{summary}"
                        summary_created += 1
                    else:
                        summary_failed += 1
                        reason = error or "Bilinmeyen özetleme hatası"
                        summary_failure_reasons[reason] = summary_failure_reasons.get(reason, 0) + 1
                except Exception as exc:
                    summary_failed += 1
                    reason = f"{type(exc).__name__}: {str(exc)[:250]}"
                    summary_failure_reasons[reason] = summary_failure_reasons.get(reason, 0) + 1
    checked = source_checked_at()
    with connect() as db:
        # Remove source-link rows left behind by older databases where the FK did not cascade.
        # Otherwise an empty listings table can still look fully duplicated during a rescan.
        db.execute("DELETE FROM listing_sources WHERE listing_id NOT IN (SELECT id FROM listings)")
        # Isolate each candidate: a bad row must not poison the whole PostgreSQL transaction.
        for index, item in enumerate(reversed(candidates)):
            savepoint = f"ingest_candidate_{index}"
            db.execute(f"SAVEPOINT {savepoint}")
            try:
                duplicate = _find_duplicate(db, item)
                if duplicate:
                    # Replace stale facts with the latest source extraction.
                    fresh_rules = item.get("eligibility_rules") or {}
                    # Replace, do not preserve stale inferred facts from earlier parser versions.
                    merged_rules = dict(fresh_rules) if isinstance(fresh_rules, dict) else {}
                    rules_value = merged_rules
                    if USE_POSTGRES:
                        from psycopg.types.json import Jsonb
                        rules_value = Jsonb(rules_value)
                    else:
                        rules_value = json.dumps(rules_value, ensure_ascii=False)
                    db.execute("UPDATE listings SET eligibility_rules=? WHERE id=?", (rules_value, duplicate["id"]))
                    positions_value = item.get("positions") or []
                    source_details_value = item.get("source_details") or {}
                    if USE_POSTGRES:
                        from psycopg.types.json import Jsonb
                        positions_value = Jsonb(positions_value)
                        source_details_value = Jsonb(source_details_value)
                    else:
                        positions_value = json.dumps(positions_value, ensure_ascii=False)
                        source_details_value = json.dumps(source_details_value, ensure_ascii=False)
                    db.execute("""UPDATE listings SET
                        title=CASE WHEN ?<>'' THEN ? ELSE title END,
                        institution=CASE WHEN institution LIKE 'Kurum bilgisi%%' THEN ? ELSE institution END,
                        description=CASE WHEN ?<>'' THEN ? ELSE description END,
                        source_url=?,source_name=?,last_checked_at=?,
                        city=?,
                        recruitment_type=?,
                        announcement_start_date=CASE WHEN ? THEN NULL WHEN ?<>'' THEN ? ELSE announcement_start_date END,
                        application_start_date=CASE WHEN ? THEN NULL WHEN ?<>'' THEN ? ELSE application_start_date END,
                        application_end_date=CASE WHEN ? THEN NULL WHEN ?<>'' THEN ? ELSE application_end_date END,
                        deadline=CASE WHEN ? THEN NULL WHEN ?<>'' THEN ? ELSE deadline END,
                        pdf_url=?,
                        application_method=?,
                        vacancy_count=?,
                        positions=?,
                        source_details=?,
                        ai_readable_content=CASE WHEN ?<>'' THEN ? ELSE ai_readable_content END
                        WHERE id=?""",
                        (item.get("title") or "",item.get("title") or "",item.get("institution"),item.get("description") or "",item.get("description") or "",item["source_url"],
                         item.get("source_name") or source_label,item.get("last_checked_at") or checked,
                         item.get("city"),item.get("recruitment_type"),
                         bool(item.get("_invalid_announcement_start_date")),item.get("announcement_start_date") or "",item.get("announcement_start_date") or "",
                         bool(item.get("_invalid_application_start_date")),item.get("application_start_date") or "",item.get("application_start_date") or "",
                         bool(item.get("_invalid_application_end_date")),item.get("application_end_date") or "",item.get("application_end_date") or "",
                         bool(item.get("_invalid_deadline")),item.get("deadline") or "",item.get("deadline") or "",item.get("pdf_url"),item.get("application_method"),
                         item.get("vacancy_count"),positions_value,source_details_value,
                         item.get("ai_readable_content") or "",item.get("ai_readable_content") or "",
                         duplicate["id"]))
                    db.execute("DELETE FROM listing_sources WHERE listing_id=?", (duplicate["id"],))
                    cur_source = db.execute("""INSERT INTO listing_sources
                        (listing_id,source_url,source_name,last_checked_at) VALUES(?,?,?,?)
                        ON CONFLICT DO NOTHING""",
                        (duplicate["id"],item.get("source_reference_url") or item["source_url"],"MemurAlım (ikincil kaynak)" if item.get("source_reference_url") else (item.get("source_name") or source_label),item.get("last_checked_at") or checked))
                    if cur_source.rowcount:
                        linked += 1
                    else:
                        skipped += 1
                    _add_official_source_links(db, duplicate["id"], item, checked)
                    duplicates += 1
                    refreshed_existing += 1
                else:
                    rules_value = item.get("eligibility_rules") or {}
                    positions_value = item.get("positions") or []
                    source_details_value = item.get("source_details") or {}
                    if USE_POSTGRES:
                        from psycopg.types.json import Jsonb
                        rules_value = Jsonb(rules_value)
                        positions_value = Jsonb(positions_value)
                        source_details_value = Jsonb(source_details_value)
                    else:
                        rules_value = json.dumps(rules_value, ensure_ascii=False)
                        positions_value = json.dumps(positions_value, ensure_ascii=False)
                        source_details_value = json.dumps(source_details_value, ensure_ascii=False)
                    cur = db.execute("""INSERT INTO listings
                        (title,institution,description,source_url,last_checked_at,status,source_name,pdf_url,eligibility_rules,city,deadline,recruitment_type,vacancy_count,application_method,announcement_start_date,application_start_date,application_end_date,positions,source_details,ai_readable_content)
                        VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                        (item["title"],item["institution"],item.get("description",""),item["source_url"],item.get("last_checked_at") or checked,
                         "approved" if auto_publish else "pending",
                         item.get("source_name") or source_label,item.get("pdf_url"),rules_value,item.get("city"),
                         item.get("deadline"),item.get("recruitment_type"),item.get("vacancy_count"),item.get("application_method"),
                         item.get("announcement_start_date"),item.get("application_start_date"),
                         item.get("application_end_date"),positions_value,source_details_value,item.get("ai_readable_content")))
                    db.execute("""INSERT INTO listing_sources
                        (listing_id,source_url,source_name,last_checked_at) VALUES(?,?,?,?)
                        ON CONFLICT DO NOTHING""",
                        (cur.lastrowid,item.get("source_reference_url") or item["source_url"],"MemurAlım (ikincil kaynak)" if item.get("source_reference_url") else (item.get("source_name") or source_label),item.get("last_checked_at") or checked))
                    _add_official_source_links(db, cur.lastrowid, item, checked)
                    inserted += 1
                    inserted_titles.append(str(item.get("title") or "")[:240])
                db.execute(f"RELEASE SAVEPOINT {savepoint}")
            except Exception as exc:
                # PostgreSQL rejects all further statements after an error until rollback.
                db.execute(f"ROLLBACK TO SAVEPOINT {savepoint}")
                db.execute(f"RELEASE SAVEPOINT {savepoint}")
                failed += 1
                skipped += 1
                if len(failure_samples) < 5:
                    failure_samples.append({
                        "title": str(item.get("title") or "")[:180],
                        "error": f"{type(exc).__name__}: {str(exc)[:500]}",
                    })
            if progress_callback:
                try:
                    progress_callback({
                        "stage": "saving",
                        "progress": 85 + int(15 * (index + 1) / max(1, len(candidates))),
                        "completed": index + 1,
                        "total": len(candidates),
                        "found": len(candidates),
                    })
                except Exception:
                    pass
    # AI enrichment queue is disabled; imported listings stay pending for manual review.
    ai_queue_added = 0
    counts = _listing_status_counts()
    return {"found":len(candidates),"inserted_pending":inserted,"inserted_titles":inserted_titles[:200],"ai_queue_added":ai_queue_added,
            "additional_sources_linked":linked,"duplicates_skipped":duplicates,
            "refreshed_existing":refreshed_existing,"failed_candidates":failed,"failure_samples":failure_samples,
            "ai_enabled":ai_enabled(),"summary_candidates_attempted":summary_attempted,
            "summary_candidates_created":summary_created,"summary_candidates_failed":summary_failed,
            "summary_candidates_skipped_no_pdf":summary_skipped_no_pdf,"summary_failure_reasons":dict(sorted(summary_failure_reasons.items(), key=lambda row: row[1], reverse=True)[:5]),"ai_candidates_attempted":ai_attempted,"ai_candidates_enriched":ai_enriched,
            "analysis_mode":"rule_based" + ("+optional_ai" if ai_enabled() else ""),
            "rule_based_candidates_attempted":rule_based_attempted,
            "rule_based_candidates_enriched":rule_based_enriched,
            "status_counts":counts,"approval_required":not auto_publish,"published_automatically":inserted if auto_publish else 0,
            "inserted_published":inserted if auto_publish else 0}

def _listing_status_counts():
    with connect() as db:
        rows = db.execute("SELECT status,COUNT(*) AS total FROM listings GROUP BY status").fetchall()
    counts = {"pending": 0, "approved": 0, "rejected": 0}
    for row in rows:
        counts[row["status"]] = int(row["total"])
    counts["all"] = sum(counts.values())
    return counts



_MEMURJET_JOB = {"status":"idle","job_id":None,"started_at":None,"finished_at":None,
                 "result":None,"error":None,"progress":0,"stage":"idle",
                 "completed":0,"total":0,"trigger":"manual","inserted_titles":[]}


def _run_memurjet_scan(job_id):
    if _MEMURJET_JOB.get("job_id") != job_id:
        return
    def report_progress(values):
        if _MEMURJET_JOB.get("job_id") == job_id:
            _MEMURJET_JOB.update(values)
    try:
        report_progress({"stage":"connecting","progress":2,"completed":0,"total":0})
        candidates = fetch_memurjet_announcements(progress_callback=report_progress)
        report_progress({"stage":"saving","progress":92,"completed":0,"total":len(candidates)})
        result = _ingest_candidates(candidates, MEMURJET_SOURCE_NAME,
                                    progress_callback=report_progress, auto_publish=True)
        # This source is configured for automatic publication. Promote only its
        # previously pending records; never revive listings rejected by an admin.
        with connect() as db:
            promoted = db.execute(
                "UPDATE listings SET status='approved' WHERE status='pending' AND source_name=?",
                (MEMURJET_SOURCE_NAME,)
            ).rowcount
        result["previously_pending_auto_published"] = promoted
        # Articles are assigned after ingestion; quality findings are logged,
        # but do not block publication.
        result["article_matching"] = editorial_article_metrics()
        source = memurjet_source_status()
        errors = source.get("errors") or []
        result["source_check"] = {"pages_checked":source.get("pages_checked"),
            "expected_total":source.get("expected_total"),"detail_errors":errors[:30],
            "pdf_cards_excluded":True}
        partial = source.get("status") != "completed" or bool(errors) or bool(result.get("failed_candidates"))
        _MEMURJET_JOB.update({"status":"partial" if partial else "completed",
            "finished_at":source_checked_at(),"result":result,
            "error":" | ".join(errors[:12]) if errors else None,
            "progress":100,"stage":"partial" if partial else "completed",
            "completed":len(candidates),"total":source.get("expected_total") or len(candidates),
            "inserted_titles":(result.get("inserted_titles") or [])[:200]})

    except Exception as exc:
        _MEMURJET_JOB.update({"status":"failed","finished_at":source_checked_at(),
            "result":None,"error":f"{type(exc).__name__}: {str(exc)[:1200]}",
            "progress":100,"stage":"failed"})

@app.post("/admin/ingest/memurjet/replace", status_code=202)
def replace_memurjet_listings(background_tasks: BackgroundTasks, request: Request,
                              x_admin_token: str | None = Header(default=None)):
    """Delete only previously imported MemurJet listings, then start a fresh source scan."""
    require_admin(request, x_admin_token)
    if _MEMURJET_JOB.get("status") == "running":
        raise HTTPException(status_code=409, detail="MemurJet taraması zaten çalışıyor.")
    with connect() as db:
        old_rows = db.execute("""SELECT id FROM listings
            WHERE LOWER(COALESCE(source_name,'')) LIKE ?
               OR LOWER(COALESCE(source_url,'')) LIKE ?""",
            ("%memurjet%", "%memurjet.com%")).fetchall()
        old_ids = [int(row["id"]) for row in old_rows]
        if old_ids:
            marks = ",".join("?" for _ in old_ids)
            # Clear only records attached to the old MemurJet listings.
            db.execute(f"DELETE FROM favorites WHERE listing_id IN ({marks})", tuple(old_ids))
            db.execute(f"DELETE FROM applications WHERE listing_id IN ({marks})", tuple(old_ids))
            db.execute(f"DELETE FROM reminders WHERE listing_id IN ({marks})", tuple(old_ids))
            db.execute(f"DELETE FROM listing_sources WHERE listing_id IN ({marks})", tuple(old_ids))
            db.execute(f"DELETE FROM listings WHERE id IN ({marks})", tuple(old_ids))
    job_id = uuid.uuid4().hex
    _MEMURJET_JOB.update({"status":"running","job_id":job_id,
        "started_at":source_checked_at(),"finished_at":None,"result":None,"error":None,
        "progress":0,"stage":"queued","completed":0,"total":0,"trigger":"replace",
        "inserted_titles":[],"deleted_old_listings":len(old_ids)})
    background_tasks.add_task(_run_memurjet_scan, job_id)
    return {"status":"started","job_id":job_id,"deleted_old_listings":len(old_ids),
            "message":"Eski MemurJet ilanları silindi; yeni tarama başlatıldı."}


@app.get("/admin/ingest/memurjet/status")
def memurjet_ingest_status(request: Request, x_admin_token: str | None = Header(default=None)):
    require_admin(request, x_admin_token)
    try:
        matching = editorial_article_metrics()
    except Exception as exc:
        matching = {"error": str(exc)[:300]}
    return {**_MEMURJET_JOB, "article_matching":matching, "source":memurjet_source_status()}


@app.post("/admin/ingest/memurjet", status_code=202)
def ingest_memurjet(background_tasks: BackgroundTasks, request: Request,
                     x_admin_token: str | None = Header(default=None)):
    require_admin(request, x_admin_token)
    if _MEMURJET_JOB.get("status") == "running":
        return {"status":"running","job_id":_MEMURJET_JOB.get("job_id")}
    job_id = uuid.uuid4().hex
    _MEMURJET_JOB.update({"status":"running","job_id":job_id,
        "started_at":source_checked_at(),"finished_at":None,"result":None,"error":None,
        "progress":0,"stage":"queued","completed":0,"total":0,"trigger":"manual",
        "inserted_titles":[]})
    background_tasks.add_task(_run_memurjet_scan, job_id)
    return {"status":"started","job_id":job_id}


_SBB_JOB = {"status": "idle", "job_id": None, "started_at": None,
           "finished_at": None, "result": None, "error": None,
           "progress": 0, "stage": "idle", "completed": 0, "total": 0,
           "trigger": "browser", "inserted_titles": []}

_MEMUROBOTU_JOB = {"status": "idle", "job_id": None, "started_at": None,
                     "finished_at": None, "result": None, "error": None,
                     "progress": 0, "stage": "idle", "completed": 0, "total": 0,
                     "trigger": "manual", "inserted_titles": []}

_KAMU1_JOB = {"status":"idle","job_id":None,"started_at":None,"finished_at":None,
              "result":None,"error":None,"progress":0,"stage":"idle",
              "completed":0,"total":0,"inserted_titles":[]}

@app.post("/ingest/sbb/browser")
async def ingest_sbb_from_browser(payload: dict, request: Request):
    raise HTTPException(410, "SBB tarayıcı botu kaldırıldı.")
    """Accept SBB notice pages and PDF text captured by the user's own browser."""
    expected = os.getenv("SBB_INGEST_TOKEN") or os.getenv("KARIYER_INGEST_TOKEN") or ""
    provided = request.headers.get("authorization", "")
    if not expected:
        raise HTTPException(503, "SBB aktarım anahtarı yapılandırılmamış")
    if not provided.startswith("Bearer ") or not hmac.compare_digest(provided[7:], expected):
        raise HTTPException(401, "Geçersiz SBB aktarım anahtarı")
    try:
        content_length = int(request.headers.get("content-length", "0") or 0)
    except ValueError:
        content_length = 0
    if content_length > 25 * 1024 * 1024:
        raise HTTPException(413, "Aktarım boyutu 25 MB sınırını aşıyor")
    records = payload.get("records")
    if not isinstance(records, list) or len(records) > 1200 or (not records and not payload.get("finalize")):
        raise HTTPException(422, "1-1200 arası SBB ilan kaydı gönderilmelidir")
    candidates, errors = [], []
    for index, record in enumerate(records):
        try:
            candidates.append(normalize_sbb_record(record))
        except Exception as exc:
            errors.append(f"{index + 1}. kayıt: {type(exc).__name__}: {str(exc)[:160]}")
    scan_id = str(payload.get("scan_id") or uuid.uuid4().hex)[:80]
    try:
        batch_index = int(payload.get("batch_index", 0))
        batch_count = int(payload.get("batch_count", 1))
    except (TypeError, ValueError):
        raise HTTPException(422, "Geçersiz aktarım parçası bilgisi")
    if batch_count < 1 or batch_count > 100 or batch_index < 0 or batch_index >= batch_count:
        raise HTTPException(422, "Aktarım parçası sınırları geçersiz")

    result = await asyncio.to_thread(_ingest_candidates, candidates, SBB_SOURCE_NAME)
    now = source_checked_at()
    new_scan = _SBB_JOB.get("scan_id") != scan_id
    previous = {} if new_scan else (_SBB_JOB.get("result") or {})
    totals = {}
    for key in ("found", "normalized", "inserted_pending", "ai_queue_added", "additional_sources_linked",
                "duplicates_skipped", "refreshed_existing", "failed_candidates",
                "summary_candidates_attempted", "summary_candidates_created",
                "summary_candidates_failed", "summary_candidates_skipped_no_pdf"):
        totals[key] = int(previous.get(key) or 0) + (len(candidates) if key == "normalized" else int(result.get(key) or 0))
    inserted_titles = (list(previous.get("inserted_titles") or []) +
                       list(result.get("inserted_titles") or []))[:200]
    failure_samples = (list(previous.get("failure_samples") or []) +
                       list(result.get("failure_samples") or []))[:30]
    all_errors = (list(previous.get("errors") or []) + errors)[:100]
    finished = batch_index + 1 >= batch_count
    status = ("partial" if all_errors or totals.get("failed_candidates") or int(payload.get("browser_failed") or 0) else "completed") if finished else "running"
    progress = int((batch_index + 1) * 100 / batch_count)
    browser_failed = int(payload.get("browser_failed") or 0) if finished else int(previous.get("browser_failed") or 0)
    aggregate = {**totals, "browser_failed": browser_failed, "inserted_titles": inserted_titles,
                 "failure_samples": failure_samples, "errors": all_errors}
    _SBB_JOB.update({
        "status": status, "job_id": scan_id, "scan_id": scan_id,
        "started_at": _SBB_JOB.get("started_at") if not new_scan else now,
        "finished_at": now if finished else None,
        "result": aggregate, "error": " | ".join(all_errors[:15]) or None,
        "progress": progress, "stage": "completed" if finished else "details",
        "completed": int(_SBB_JOB.get("completed") or 0) + len(records) if not new_scan else len(records),
        "total": int(payload.get("total_records") or (batch_count * 12)),
        "trigger": "browser", "inserted_titles": inserted_titles,
    })
    return {"source": SBB_SOURCE_NAME, "received": len(records),
            "normalized": totals["normalized"], "batch_index": batch_index,
            "batch_count": batch_count, "status": status, "progress": progress,
            "errors": errors[:20], **aggregate}


@app.post("/ingest/kariyer-kapisi/browser")
async def ingest_kariyer_kapisi_from_browser(payload: dict, request: Request):
    raise HTTPException(410, "Kariyer Kapısı kaynağı kapatıldı. Tek kaynak SBB Kamu İlan.")
    """Accept public source records fetched by a user's browser in Türkiye."""
    expected = os.getenv("KARIYER_INGEST_TOKEN", "")
    provided = request.headers.get("authorization", "")
    if not expected:
        raise HTTPException(503, "Tarayıcı aktarım anahtarı yapılandırılmamış")
    if not provided.startswith("Bearer ") or not hmac.compare_digest(provided[7:], expected):
        raise HTTPException(401, "Geçersiz aktarım anahtarı")
    try:
        content_length = int(request.headers.get("content-length", "0") or 0)
    except ValueError:
        content_length = 0
    if content_length > 25 * 1024 * 1024:
        raise HTTPException(413, "Aktarım boyutu 25 MB sınırını aşıyor")
    records = payload.get("records")
    if not isinstance(records, list) or not records or len(records) > 1200:
        raise HTTPException(422, "1-1200 arası ilan kaydı gönderilmelidir")
    candidates = []
    errors = []
    for index, record in enumerate(records):
        if not isinstance(record, dict):
            errors.append(f"{index + 1}. kayıt biçimi geçersiz")
            continue
        detail_value = record.get("detail") if isinstance(record.get("detail"), dict) else {}
        if detail_value.get("_readError") or detail_value.get("_positionsReadError") or record.get("_error"):
            errors.append(f"{index + 1}. kayıt ayrıntısı kısmi: {str(detail_value.get('_readError') or detail_value.get('_positionsReadError') or record.get('_error'))[:120]}")
        try:
            candidates.append(normalize_public_record(
                record.get("listing"), detail_value, record.get("positions") or []
            ))
        except Exception as exc:
            errors.append(f"{index + 1}. kayıt: {type(exc).__name__}: {str(exc)[:120]}")
    if not candidates:
        mark_browser_scan_status(len(records), 0, "Hiçbir ilan ayrıntısı doğrulanamadı")
        raise HTTPException(422, "Gönderilen kayıtlardan kullanılabilir ilan üretilemedi")
    result = await asyncio.to_thread(_ingest_candidates, candidates, "Kariyer Kapısı")
    error_summary = " | ".join(errors[:15]) if errors else None
    mark_browser_scan_status(len(records), len(candidates), error_summary)
    job_id = uuid.uuid4().hex
    _MEMUROBOTU_JOB.update({
        "status": "partial" if errors else "completed",
        "job_id": job_id,
        "started_at": source_checked_at(),
        "finished_at": source_checked_at(),
        "result": result,
        "error": error_summary,
        "progress": 100,
        "stage": "completed",
        "completed": len(candidates),
        "total": len(records),
        "trigger": "browser",
        "inserted_titles": (result.get("inserted_titles") or [])[:200],
    })

    return {
        "source": "Kariyer Kapısı",
        "received": len(records),
        "normalized": len(candidates),
        "errors": errors[:20],
        **result,
    }


@app.post("/ingest/kariyer-kapisi/github-actions")
async def ingest_kariyer_kapisi_from_github_actions(payload: dict, request: Request):
    raise HTTPException(410, "Kariyer Kapısı kaynağı kapatıldı. Tek kaynak SBB Kamu İlan.")
    """Accept public Kariyer Kapisi records from the repository's scheduled GitHub workflow using OIDC."""
    authorization = request.headers.get("authorization", "")
    if not authorization.startswith("Bearer "):
        raise HTTPException(401, "GitHub Actions kimlik doğrulaması gerekli")
    token = authorization[7:].strip()
    if not token or len(token) > 20000:
        raise HTTPException(401, "GitHub Actions kimlik belirteci geçersiz")
    try:
        import jwt
        jwks = jwt.PyJWKClient(
            "https://token.actions.githubusercontent.com/.well-known/jwks",
            cache_jwk_set=True, lifespan=3600, timeout=8
        )
        signing_key = jwks.get_signing_key_from_jwt(token)
        claims = jwt.decode(
            token, signing_key.key, algorithms=["RS256"],
            audience="kamupusula-kariyer-ingest",
            issuer="https://token.actions.githubusercontent.com",
            options={"require": ["exp", "iat", "iss", "aud", "sub"]}
        )
    except Exception as exc:
        raise HTTPException(401, "GitHub Actions kimlik belirteci doğrulanamadı") from exc
    if (claims.get("repository") != "adense43-max/KAMUPUSULA"
            or str(claims.get("repository_id")) != "1482065008"
            or claims.get("ref") != "refs/heads/main"
            or claims.get("workflow_ref") !=
               "adense43-max/KAMUPUSULA/.github/workflows/kariyer-kapisi-mirror.yml@refs/heads/main"
            or claims.get("event_name") not in {"schedule", "workflow_dispatch", "push"}):
        raise HTTPException(403, "Bu GitHub iş akışının ilan aktarım yetkisi yok")
    try:
        content_length = int(request.headers.get("content-length", "0") or 0)
    except ValueError:
        content_length = 0
    if content_length > 25 * 1024 * 1024:
        raise HTTPException(413, "Aktarım boyutu 25 MB sınırını aşıyor")
    records = payload.get("records")
    if not isinstance(records, list) or not records or len(records) > 1200:
        raise HTTPException(422, "1-1200 arası ilan kaydı gönderilmelidir")
    candidates = []
    errors = []
    for index, record in enumerate(records):
        if not isinstance(record, dict):
            errors.append(f"{index + 1}. kayıt biçimi geçersiz")
            continue
        detail_value = record.get("detail") if isinstance(record.get("detail"), dict) else {}
        if detail_value.get("_readError") or detail_value.get("_positionsReadError") or record.get("_error"):
            errors.append(f"{index + 1}. kayıt ayrıntısı eksik")
        try:
            candidates.append(normalize_public_record(
                record.get("listing"), detail_value, record.get("positions") or []
            ))
        except Exception as exc:
            errors.append(f"{index + 1}. kayıt: {type(exc).__name__}: {str(exc)[:120]}")
    if not candidates:
        mark_browser_scan_status(len(records), 0, "Hiçbir ilan ayrıntısı doğrulanamadı")
        raise HTTPException(422, "Gönderilen kayıtlardan kullanılabilir ilan üretilemedi")
    result = await asyncio.to_thread(_ingest_candidates, candidates, "Kariyer Kapısı")
    error_summary = " | ".join(errors[:15]) if errors else None
    mark_browser_scan_status(len(records), len(candidates), error_summary)
    job_id = uuid.uuid4().hex
    _MEMUROBOTU_JOB.update({
        "status": "partial" if errors else "completed",
        "job_id": job_id,
        "started_at": source_checked_at(),
        "finished_at": source_checked_at(),
        "result": result,
        "error": error_summary,
        "progress": 100,
        "stage": "completed",
        "completed": len(candidates),
        "total": len(records),
        "trigger": "github-actions",
        "inserted_titles": (result.get("inserted_titles") or [])[:200],
    })

    return {
        "source": "Kariyer Kapısı",
        "received": len(records),
        "normalized": len(candidates),
        "errors": errors[:20],
        **result,
    }


def _run_memurobotu_scan(job_id: str, force_summary_refresh: bool = False):
    if _MEMUROBOTU_JOB.get("job_id") != job_id:
        return
    def report_progress(values):
        if _MEMUROBOTU_JOB.get("job_id") == job_id:
            _MEMUROBOTU_JOB.update(values)
    try:
        print("[MemuRobotu] herkese açık ilan listesi taraması başladı:", job_id)
        report_progress({"stage":"connecting","progress":2,"completed":0,"total":0})
        candidates = fetch_memurobotu_announcements(progress_callback=report_progress)
        report_progress({"stage":"saving","progress":92,"completed":0,"total":len(candidates)})
        result = _ingest_candidates(
            candidates, "MemuRobotu", progress_callback=report_progress,
            force_summary_refresh=force_summary_refresh,
        )
        source = memurobotu_source_status()
        errors = source.get("detail_errors") or []
        result["source_check"] = {
            "pages_checked": source.get("pages_checked"),
            "expected_total": source.get("expected_total"),
            "details_found": source.get("found"),
            "details_normalized": source.get("normalized"),
            "detail_errors": errors[:30],
        }
        partial = (source.get("status") != "completed" or bool(errors)
                   or bool(result.get("failed_candidates")))
        _MEMUROBOTU_JOB.update({
            "status":"partial" if partial else "completed",
            "finished_at":source_checked_at(), "result":result,
            "error":" | ".join(str(x.get("error") or x) for x in errors[:12]) if errors else None,
            "progress":100, "stage":"partial" if partial else "completed",
            "completed":len(candidates), "total":source.get("expected_total") or len(candidates),
            "inserted_titles":(result.get("inserted_titles") or [])[:200],
        })
        print("[MemuRobotu] tarama tamamlandı:", result)
    except Exception as exc:
        _MEMUROBOTU_JOB.update({
            "status":"failed", "finished_at":source_checked_at(), "result":None,
            "error":f"{type(exc).__name__}: {str(exc)[:1200]}",
            "progress":100, "stage":"failed",
        })
        print("[MemuRobotu] tarama hatası:", type(exc).__name__, str(exc)[:500])


@app.post("/admin/ingest/kariyer-kapisi", status_code=202)
@app.post("/admin/ingest/memuralim", status_code=202)
@app.post("/admin/ingest/memurobotu", status_code=202)
def ingest_memurobotu(background_tasks: BackgroundTasks, request: Request,
                       x_admin_token: str | None = Header(default=None)):
    require_admin(request, x_admin_token)
    if _MEMUROBOTU_JOB.get("status") == "running":
        return {"status":"running", "job_id":_MEMUROBOTU_JOB.get("job_id")}
    job_id = uuid.uuid4().hex
    _MEMUROBOTU_JOB.update({
        "status":"running", "job_id":job_id, "started_at":source_checked_at(),
        "finished_at":None, "result":None, "error":None, "progress":0,
        "stage":"queued", "completed":0, "total":0, "trigger":"manual",
        "inserted_titles":[],
    })
    background_tasks.add_task(_run_memurobotu_scan, job_id)
    return {"status":"started", "job_id":job_id, "source":"MemuRobotu"}


@app.post("/admin/refresh/memurobotu", status_code=202)
def refresh_memurobotu_listings(background_tasks: BackgroundTasks, request: Request,
                                x_admin_token: str | None = Header(default=None)):
    require_admin(request, x_admin_token)
    if _MEMUROBOTU_JOB.get("status") == "running":
        raise HTTPException(409, "MemuRobotu taraması zaten çalışıyor.")
    job_id = uuid.uuid4().hex
    _MEMUROBOTU_JOB.update({
        "status":"running", "job_id":job_id, "started_at":source_checked_at(),
        "finished_at":None, "result":None, "error":None, "progress":0,
        "stage":"queued", "completed":0, "total":0, "trigger":"refresh",
        "inserted_titles":[],
    })
    background_tasks.add_task(_run_memurobotu_scan, job_id, True)
    return {"status":"started", "job_id":job_id, "source":"MemuRobotu"}


@app.get("/admin/ingest/kariyer-kapisi/status")
@app.get("/admin/ingest/memuralim/status")
@app.get("/admin/ingest/memurobotu/status")
def memurobotu_scan_status(request: Request, x_admin_token: str | None = Header(default=None)):
    require_admin(request, x_admin_token)
    return {**_MEMUROBOTU_JOB, "source":"MemuRobotu", "source_status":memurobotu_source_status()}


@app.get("/admin/refresh/memurobotu/status")
def memurobotu_refresh_status(request: Request, x_admin_token: str | None = Header(default=None)):
    require_admin(request, x_admin_token)
    return {**_MEMUROBOTU_JOB, "source":"MemuRobotu", "source_status":memurobotu_source_status()}


@app.post("/admin/ingest/all", status_code=202)
def ingest_all(background_tasks: BackgroundTasks, request: Request,
               x_admin_token: str | None = Header(default=None)):
    """Run independent public collectors together; each source keeps its own status."""
    require_admin(request, x_admin_token)
    started = []
    if _MEMUROBOTU_JOB.get("status") != "running":
        job_id = uuid.uuid4().hex
        _MEMUROBOTU_JOB.update({
            "status":"running", "job_id":job_id, "started_at":source_checked_at(),
            "finished_at":None, "result":None, "error":None, "progress":0,
            "stage":"queued", "completed":0, "total":0, "trigger":"all-sources",
            "inserted_titles":[],
        })
        background_tasks.add_task(_run_memurobotu_scan, job_id)
        started.append("MemuRobotu")
    if _MEMURJET_JOB.get("status") != "running":
        job_id = uuid.uuid4().hex
        _MEMURJET_JOB.update({
            "status":"running", "job_id":job_id, "started_at":source_checked_at(),
            "finished_at":None, "result":None, "error":None, "progress":0,
            "stage":"queued", "completed":0, "total":0, "trigger":"all-sources",
            "inserted_titles":[],
        })
        background_tasks.add_task(_run_memurjet_scan, job_id)
        started.append("MemurJet")
    return {
        "status":"started" if started else "running",
        "started_sources":started,
        "source_status":{
            "MemuRobotu":_MEMUROBOTU_JOB.get("status"),
            "MemurJet":_MEMURJET_JOB.get("status"),
            "SBB Kamu İlan":"Tarayıcı aktarımıyla ayrı doğrulama gerekir",
        },
        "message":"Birden fazla bağımsız kaynak taraması başlatıldı. Yinelenen ilanlar ortak kayıt eşleştirmesiyle kontrol edilir.",
    }



def _run_kamu1_scan(job_id: str, max_articles: int):
    if _KAMU1_JOB.get("job_id") != job_id:
        return
    def report_progress(values):
        if _KAMU1_JOB.get("job_id") == job_id:
            _KAMU1_JOB.update(values)
    try:
        print("[Kamu1] tarama başladı:", job_id)
        report_progress({"stage":"connecting","progress":1,"completed":0,"total":0})
        candidates = fetch_kamu1_announcements(progress_callback=report_progress, max_articles=max_articles)
        report_progress({"stage":"saving","progress":92,"completed":0,"total":len(candidates)})
        result = _ingest_candidates(candidates, "Kamu1", progress_callback=report_progress)
        status = kamu1_source_status()
        result["source_check"] = {
            "result":status.get("last_result"), "found":status.get("candidates_found"),
            "expected":status.get("total_count"), "filtered_non_recruitment":status.get("filtered_non_recruitment", 0), "error":status.get("error")
        }
        partial = status.get("last_result") != "success"
        _KAMU1_JOB.update({
            "status":"partial" if partial else "completed", "finished_at":source_checked_at(),
            "result":result, "error":status.get("error") if partial else None,
            "progress":100, "stage":"partial" if partial else "completed",
            "completed":len(candidates), "total":len(candidates),
            "inserted_titles":(result.get("inserted_titles") or [])[:200]
        })
        print("[Kamu1] tarama sonucu:", result)
    except Exception as exc:
        print("[Kamu1] tarama hatası:", type(exc).__name__, str(exc)[:500])
        _KAMU1_JOB.update({"status":"failed","finished_at":source_checked_at(),
                           "result":None,"error":f"{type(exc).__name__}: {str(exc)[:1200]}",
                           "stage":"failed","progress":100})


@app.get("/admin/ingest/kamu1/status")
def kamu1_ingest_status(request: Request, x_admin_token: str | None = Header(default=None)):
    require_admin(request, x_admin_token)
    raise HTTPException(410, "Kamu1 kaynağı iptal edildi. Tek kaynak SBB Kamu İlan.")


@app.post("/admin/ingest/kamu1", status_code=202)
def ingest_kamu1(background_tasks: BackgroundTasks, request: Request,
                 x_admin_token: str | None = Header(default=None),
                 max_articles: int = Query(default=120, ge=1, le=500)):
    require_admin(request, x_admin_token)
    raise HTTPException(410, "Kamu1 kaynağı iptal edildi. Tek kaynak SBB Kamu İlan.")
    if _KAMU1_JOB.get("status") == "running":
        return {"status":"running","job_id":_KAMU1_JOB.get("job_id")}
    job_id = uuid.uuid4().hex
    _KAMU1_JOB.update({"status":"running","job_id":job_id,
                       "started_at":source_checked_at(),"finished_at":None,
                       "result":None,"error":None,"progress":0,"stage":"queued",
                       "completed":0,"total":0,"trigger":"manual","inserted_titles":[]})
    background_tasks.add_task(_run_kamu1_scan, job_id, max_articles)
    return {"status":"started","job_id":job_id}


# Personalization, saved searches, application tracking and reminders.
# These user_id routes remain development-only until verified authentication is deployed.
@app.put("/users/{user_id}/profile")
def save_user_profile(user_id: str, profile: UserProfile):
    require_dev_user_routes()
    if not user_id or len(user_id) > 120:
        raise HTTPException(400, "Geçersiz kullanıcı")
    values = profile.model_dump()
    with connect() as db:
        db.execute("""INSERT INTO user_profiles(user_id,city,education_level,department,kpss_score_type)
            VALUES(?,?,?,?,?) ON CONFLICT(user_id) DO UPDATE SET
            city=excluded.city, education_level=excluded.education_level,
            department=excluded.department, kpss_score_type=excluded.kpss_score_type,
            updated_at=CURRENT_TIMESTAMP""",
            (user_id, values["city"], values["education_level"], values["department"], values["kpss_score_type"]))
    return {"saved": True, "profile": values}


@app.get("/users/{user_id}/profile")
def get_user_profile(user_id: str):
    require_dev_user_routes()
    with connect() as db:
        row = db.execute("SELECT city,education_level,department,kpss_score_type FROM user_profiles WHERE user_id=?", (user_id,)).fetchone()
    return dict(row) if row else None


@app.get("/users/{user_id}/feed")
def personalized_feed(user_id: str):
    require_dev_user_routes()
    with connect() as db:
        profile = db.execute("SELECT * FROM user_profiles WHERE user_id=?", (user_id,)).fetchone()
        rows = db.execute(f"SELECT * FROM listings WHERE status='approved' AND {_ACTIVE_DEADLINE_SQL} ORDER BY deadline IS NULL,deadline ASC,id DESC LIMIT 300", (_istanbul_today(),)).fetchall()
    if not profile:
        return {"profile_required": True, "listings": []}
    result = []
    for row in rows:
        item = listing_dict(row)
        # Missing listing metadata is not treated as a match. This is a relevance
        # shortlist, not a legally binding eligibility decision.
        if profile["city"] and item.get("city") and _identity_text(profile["city"]) != _identity_text(item["city"]):
            continue
        rules = item.get("eligibility_rules") or {}
        allowed_education = rules.get("education_levels") or []
        if profile["education_level"] and allowed_education and profile["education_level"] not in allowed_education:
            continue
        allowed_departments = rules.get("departments") or []
        if profile["department"] and allowed_departments and not any(_identity_text(profile["department"]) == _identity_text(x) for x in allowed_departments):
            continue
        score_types = rules.get("kpss_score_types") or []
        if profile["kpss_score_type"] and score_types and profile["kpss_score_type"] not in score_types:
            continue
        result.append(item)
    return {"profile_required": False, "listings": result}


@app.post("/users/{user_id}/saved-searches", status_code=201)
def create_saved_search(user_id: str, item: SavedSearchCreate):
    require_dev_user_routes()
    with connect() as db:
        cur = db.execute("""INSERT INTO saved_searches(user_id,name,city,institution_type,education_level,department,kpss_score_type)
            VALUES(?,?,?,?,?,?,?)""", (user_id,item.name,item.city,item.institution_type,item.education_level,item.department,item.kpss_score_type))
        row = db.execute("SELECT * FROM saved_searches WHERE id=?", (cur.lastrowid,)).fetchone()
    return dict(row)


@app.get("/users/{user_id}/saved-searches")
def list_saved_searches(user_id: str):
    require_dev_user_routes()
    with connect() as db:
        return [dict(r) for r in db.execute("SELECT * FROM saved_searches WHERE user_id=? ORDER BY id DESC", (user_id,)).fetchall()]


@app.post("/users/{user_id}/applications", status_code=201)
def upsert_application(user_id: str, item: ApplicationCreate):
    require_dev_user_routes()
    with connect() as db:
        listing = db.execute("SELECT id FROM listings WHERE id=? AND status='approved'", (item.listing_id,)).fetchone()
        if not listing:
            raise HTTPException(404, "Yayımlanmış ilan bulunamadı")
        db.execute("""INSERT INTO applications(user_id,listing_id,status,note,result_date,exam_date,interview_date)
            VALUES(?,?,?,?,?,?,?) ON CONFLICT(user_id,listing_id) DO UPDATE SET
            status=excluded.status,note=excluded.note,result_date=excluded.result_date,
            exam_date=excluded.exam_date,interview_date=excluded.interview_date,updated_at=CURRENT_TIMESTAMP""",
            (user_id,item.listing_id,item.status,item.note,item.result_date,item.exam_date,item.interview_date))
        row = db.execute("SELECT * FROM applications WHERE user_id=? AND listing_id=?", (user_id,item.listing_id)).fetchone()
    return dict(row)


@app.get("/users/{user_id}/applications")
def list_applications(user_id: str):
    require_dev_user_routes()
    with connect() as db:
        return [dict(r) for r in db.execute("""SELECT a.*,l.title,l.institution,l.deadline,l.source_url
            FROM applications a JOIN listings l ON l.id=a.listing_id
            WHERE a.user_id=? ORDER BY a.updated_at DESC""", (user_id,)).fetchall()]


@app.post("/users/{user_id}/reminders", status_code=201)
def create_reminder(user_id: str, item: ReminderCreate):
    require_dev_user_routes()
    with connect() as db:
        if item.listing_id is not None:
            listing = db.execute("SELECT id FROM listings WHERE id=? AND status='approved'", (item.listing_id,)).fetchone()
            if not listing:
                raise HTTPException(404, "Yayımlanmış ilan bulunamadı")
        cur = db.execute("""INSERT INTO reminders(user_id,listing_id,kind,remind_at,note)
            VALUES(?,?,?,?,?)""", (user_id,item.listing_id,item.kind,item.remind_at,item.note))
        return dict(db.execute("SELECT * FROM reminders WHERE id=?", (cur.lastrowid,)).fetchone())


@app.get("/users/{user_id}/reminders")
def list_reminders(user_id: str):
    require_dev_user_routes()
    with connect() as db:
        return [dict(r) for r in db.execute("SELECT * FROM reminders WHERE user_id=? ORDER BY remind_at", (user_id,)).fetchall()]


@app.get("/listings/{listing_id}/sources")
def listing_source_links(listing_id: int):
    """Return verified official destinations before any aggregator fallback."""
    with connect() as db:
        row = db.execute(
            f"SELECT source_name,source_url,last_checked_at FROM listings WHERE id=? AND status='approved' AND {_ACTIVE_DEADLINE_SQL}",
            (listing_id, _istanbul_today())
        ).fetchone()
        if not row:
            raise HTTPException(404, "Yayımlanmış ilan bulunamadı")
        sources = db.execute(
            """SELECT source_name,source_url,last_checked_at FROM listing_ai_sources
               WHERE listing_id=? AND source_name NOT IN ('Web araması adayı','Groq web araması adayı')
               UNION SELECT source_name,source_url,last_checked_at FROM listing_sources WHERE listing_id=?""",
            (listing_id, listing_id)
        ).fetchall()
        links=[]
        seen=set()
        for source in sources:
            url=str(source["source_url"] or "")
            parsed=urlsplit(url)
            host=(parsed.hostname or "").lower().rstrip(".")
            if parsed.scheme=="https" and any(host==suffix or host.endswith("."+suffix)
                    for suffix in ("gov.tr","edu.tr","bel.tr","k12.tr")) and url not in seen:
                seen.add(url)
                links.append(dict(source))
        primary=dict(row)
        primary_host=(urlsplit(str(primary.get("source_url") or "")).hostname or "").lower().rstrip(".")
        if primary.get("source_url") and primary["source_url"] not in seen and not (
            (primary_host=="memuralim.com.tr" or primary_host.endswith(".memuralim.com.tr")) and links
        ):
            links.append(primary)
        return links


@app.get("/users/{user_id}/favorites")
def get_favorites(user_id: str):
    require_dev_user_routes()
    # Development scaffold only: replace path-based identity with verified auth before production.
    with connect() as db:
        rows = db.execute(f"SELECT l.* FROM listings l JOIN favorites f ON f.listing_id=l.id WHERE f.user_id=? AND (COALESCE(NULLIF(l.application_end_date,''),NULLIF(l.deadline,'')) IS NULL OR substr(COALESCE(NULLIF(l.application_end_date,''),NULLIF(l.deadline,'')),1,10) >= ?) ORDER BY f.created_at DESC", (user_id, _istanbul_today())).fetchall()
        return [listing_dict(row) for row in rows]


@app.post("/users/{user_id}/favorites/{listing_id}", response_model=FavoriteOut)
def add_favorite(user_id: str, listing_id: int):
    require_dev_user_routes()
    # Development scaffold only: user_id is not authenticated. Never expose this as a production API.
    if not user_id or len(user_id) > 120:
        raise HTTPException(400, "Geçersiz kullanıcı")
    with connect() as db:
        listing = db.execute("SELECT id FROM listings WHERE id=? AND status='approved'", (listing_id,)).fetchone()
        if not listing:
            raise HTTPException(404, "Yayımlanmış ilan bulunamadı")
        count = db.execute("SELECT COUNT(*) AS n FROM favorites WHERE user_id=?", (user_id,)).fetchone()["n"]
        exists = db.execute("SELECT 1 FROM favorites WHERE user_id=? AND listing_id=?", (user_id, listing_id)).fetchone()
        if not exists and count >= 2:
            raise HTTPException(409, "Ücretsiz hesap en fazla 2 ilanı favorileyebilir")
        db.execute("INSERT INTO favorites(user_id,listing_id) VALUES(?,?) ON CONFLICT DO NOTHING", (user_id, listing_id))
        count = db.execute("SELECT COUNT(*) AS n FROM favorites WHERE user_id=?", (user_id,)).fetchone()["n"]
        return {"user_id": user_id, "listing_id": listing_id, "favorite_count": count}


@app.delete("/users/{user_id}/favorites/{listing_id}")
def remove_favorite(user_id: str, listing_id: int):
    require_dev_user_routes()
    with connect() as db:
        db.execute("DELETE FROM favorites WHERE user_id=? AND listing_id=?", (user_id, listing_id))
        return {"removed": True}


# Safe first-stage development center: audits and task tracking only.
# Source-code modification and production deployment remain disabled.
@app.get("/admin/ai-gelistirici", include_in_schema=False)
def ai_developer_page():
    return FileResponse(Path(__file__).with_name("ai_developer.html"))


@app.get("/admin/ai-developer/dashboard")
def ai_developer_dashboard(request: Request, x_admin_token: str | None = Header(default=None)):
    require_admin(request, x_admin_token)
    with connect() as db:
        counts = db.execute("""SELECT
            (SELECT COUNT(*) FROM listings) AS total_listings,
            (SELECT COUNT(*) FROM listings WHERE status='approved') AS approved_listings,
            (SELECT COUNT(*) FROM listings WHERE status='pending') AS pending_listings,
            (SELECT COUNT(*) FROM ai_dev_tasks WHERE status IN ('new','queued')) AS open_tasks""").fetchone()
        tasks = db.execute("SELECT id,title,description,priority,status,created_at FROM ai_dev_tasks ORDER BY id DESC LIMIT 20").fetchall()
        reports = db.execute("SELECT id,title,status,summary,details,created_at FROM ai_dev_reports ORDER BY id DESC LIMIT 10").fetchall()
    labels = {"new":"Yeni","queued":"Kuyrukta","in_progress":"İşleniyor","completed":"Tamamlandı","rejected":"Reddedildi"}
    return {
        "total_listings": counts["total_listings"], "approved_listings": counts["approved_listings"],
        "pending_listings": counts["pending_listings"], "open_tasks": counts["open_tasks"],
        "model_status": "Açık kaynak model bağlantısı bekleniyor",
        "code_changes_enabled": False,
        "tasks": [{**dict(t), "status_label":labels.get(t["status"],t["status"])} for t in tasks],
        "reports": [dict(r) for r in reports],
    }


@app.post("/admin/ai-developer/audit")
def ai_developer_audit(request: Request, x_admin_token: str | None = Header(default=None)):
    require_admin(request, x_admin_token)
    with connect() as db:
        total = db.execute("SELECT COUNT(*) AS n FROM listings").fetchone()["n"]
        approved = db.execute("SELECT COUNT(*) AS n FROM listings WHERE status='approved'").fetchone()["n"]
        pending = db.execute("SELECT COUNT(*) AS n FROM listings WHERE status='pending'").fetchone()["n"]
        rejected = db.execute("SELECT COUNT(*) AS n FROM listings WHERE status='rejected'").fetchone()["n"]
        missing_source = db.execute("SELECT COUNT(*) AS n FROM listings WHERE source_url IS NULL OR TRIM(source_url)=''").fetchone()["n"]
        missing_deadline = db.execute("SELECT COUNT(*) AS n FROM listings WHERE (application_end_date IS NULL OR TRIM(application_end_date)='') AND (deadline IS NULL OR TRIM(deadline)='')").fetchone()["n"]
        short_content = db.execute("SELECT COUNT(*) AS n FROM listings WHERE LENGTH(COALESCE(description,'')) < 350 AND LENGTH(COALESCE(ai_readable_content,'')) < 350").fetchone()["n"]
        event_count = db.execute("SELECT COUNT(*) AS n FROM analytics_events").fetchone()["n"]
    checks = [
        {"title":"Veritabanı bağlantısı","level":"good","detail":"Veritabanı sorguları başarıyla tamamlandı."},
        {"title":"İlan kayıtları","level":"good" if total else "critical","detail":f"Toplam {total} ilan; {approved} yayında, {pending} incelemede, {rejected} reddedilmiş."},
        {"title":"Resmî kaynak bağlantıları","level":"good" if not missing_source else "warning","detail":f"{missing_source} ilanda kaynak bağlantısı eksik."},
        {"title":"Son başvuru tarihleri","level":"good" if not missing_deadline else "warning","detail":f"{missing_deadline} ilanda son başvuru tarihi belirtilmemiş."},
        {"title":"İlan açıklaması kapsamı","level":"good" if not short_content else "warning","detail":f"{short_content} ilanda açıklama 350 karakterden kısa veya boş."},
        {"title":"Kullanım analitiği","level":"good" if event_count else "warning","detail":f"Analitik tablosunda {event_count} olay kaydı var."},
    ]
    suggestions=[]
    if missing_source: suggestions.append(f"{missing_source} ilanın resmî kaynak bağlantısını tamamla ve doğrula.")
    if missing_deadline: suggestions.append(f"{missing_deadline} ilanın başvuru bitiş tarihini kaynak duyurudan kontrol et.")
    if short_content: suggestions.append(f"{short_content} ilanın açıklama içeriğini zenginleştir; eksik bilgileri tahmin etme.")
    if pending: suggestions.append(f"İnceleme bekleyen {pending} ilanı yönetici onay kuyruğunda değerlendir.")
    if not event_count: suggestions.append("Kullanıcı davranışlarını ölçmek için analitik izleme akışını doğrula.")
    if not suggestions: suggestions.append("Temel veri kontrollerinde belirgin eksik bulunmadı; mobil kullanılabilirlik ve kaynak güncelliği testlerine geç.")
    details=json.dumps({"checks":checks,"suggestions":suggestions},ensure_ascii=False)
    summary=f"{total} ilan incelendi. {sum(1 for x in checks if x['level']!='good')} kontrol uyarı verdi; {len(suggestions)} geliştirme önerisi üretildi."
    with connect() as db:
        cur=db.execute("INSERT INTO ai_dev_reports(title,status,summary,details) VALUES(?,?,?,?)",
                       ("KamuPusula proje analiz raporu","completed",summary,details))
        row=db.execute("SELECT id,title,status,summary,details,created_at FROM ai_dev_reports WHERE id=?",(cur.lastrowid,)).fetchone()
    return dict(row)


@app.post("/admin/ai-developer/tasks", status_code=201)
def ai_developer_create_task(payload: dict, request: Request, x_admin_token: str | None = Header(default=None)):
    require_admin(request, x_admin_token)
    title=str(payload.get("title","")).strip()
    description=str(payload.get("description","")).strip()
    priority=str(payload.get("priority","normal")).lower()
    if not title or len(title)>160 or not description or len(description)>3000:
        raise HTTPException(422,"Başlık ve açıklama zorunludur; başlık en fazla 160, açıklama en fazla 3000 karakter olabilir.")
    if priority not in {"low","normal","high"}: raise HTTPException(422,"Geçersiz öncelik.")
    with connect() as db:
        cur=db.execute("INSERT INTO ai_dev_tasks(title,description,priority,status) VALUES(?,?,?,'new')",(title,description,priority))
        row=db.execute("SELECT id,title,description,priority,status,created_at FROM ai_dev_tasks WHERE id=?",(cur.lastrowid,)).fetchone()
    return dict(row)


# Serve the SEO-built public website from the same Cloud Run service as the API.
_STATIC_WEB_DIR = Path(os.getenv(
    "KAMUPUSULA_STATIC_DIR",
    str(Path(__file__).resolve().parents[1] / "public"),
))
app.mount("/", StaticFiles(directory=str(_STATIC_WEB_DIR), html=True, check_dir=False), name="website")
