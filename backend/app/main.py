import json
import os
from contextlib import asynccontextmanager
from fastapi import FastAPI, Header, HTTPException, Query
from fastapi.responses import FileResponse
from pathlib import Path
from .db import connect, init_db
from .eligibility import evaluate_eligibility
from .schemas import EligibilityProfile, ListingCreate, ListingOut, FavoriteOut
from .sources.osym import fetch_announcements, checked_at

ADMIN_TOKEN = os.getenv("KAMUPUSULA_ADMIN_TOKEN")


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    yield


app = FastAPI(title="KamuPusula API", version="0.2.0")


def require_admin(token: str | None):
    if not ADMIN_TOKEN:
        raise HTTPException(503, "Yönetici erişimi yapılandırılmamış")
    if token != ADMIN_TOKEN:
        raise HTTPException(401, "Yetkisiz yönetici erişimi")


def listing_dict(row):
    item = dict(row)
    raw_rules = item.get("eligibility_rules") or "{}"
    try:
        item["eligibility_rules"] = json.loads(raw_rules) if isinstance(raw_rules, str) else raw_rules
    except (TypeError, ValueError):
        item["eligibility_rules"] = {}
    return item


@app.get("/admin", include_in_schema=False)
def admin_dashboard():
    return FileResponse(Path(__file__).with_name("admin.html"))


@app.get("/health")
def health():
    return {"status": "ok", "service": "kamupusula-api"}


@app.get("/listings", response_model=list[ListingOut])
def list_listings(q: str | None = Query(default=None, max_length=120), institution: str | None = None):
    sql = "SELECT * FROM listings WHERE status='approved'"
    args: list[str] = []
    if q:
        sql += " AND (title LIKE ? OR description LIKE ?)"
        args.extend([f"%{q}%", f"%{q}%"])
    if institution:
        sql += " AND institution LIKE ?"
        args.append(f"%{institution}%")
    sql += " ORDER BY deadline IS NULL, deadline ASC, id DESC LIMIT 200"
    with connect() as db:
        return [listing_dict(row) for row in db.execute(sql, args).fetchall()]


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
    try:
        rules = json.loads(row["eligibility_rules"] or "{}")
    except (TypeError, ValueError):
        rules = {}
    return evaluate_eligibility(profile.model_dump(), rules)


@app.post("/admin/listings", response_model=ListingOut, status_code=201)
def submit_listing(payload: ListingCreate, x_admin_token: str | None = Header(default=None)):
    require_admin(x_admin_token)
    with connect() as db:
        cur = db.execute(
            "INSERT INTO listings(title,institution,description,source_url,last_checked_at,deadline,status,eligibility_rules) VALUES(?,?,?,?,?,?,'pending',?)",
            (payload.title, payload.institution, payload.description, str(payload.source_url),
             payload.last_checked_at, payload.deadline, json.dumps(payload.eligibility_rules, ensure_ascii=False)),
        )
        row = db.execute("SELECT * FROM listings WHERE id=?", (cur.lastrowid,)).fetchone()
        return listing_dict(row)


@app.get("/admin/listings/pending", response_model=list[ListingOut])
def pending_listings(x_admin_token: str | None = Header(default=None)):
    require_admin(x_admin_token)
    with connect() as db:
        return [listing_dict(row) for row in db.execute(
            "SELECT * FROM listings WHERE status='pending' ORDER BY id"
        ).fetchall()]


@app.post("/admin/listings/{listing_id}/decision", response_model=ListingOut)
def decide_listing(listing_id: int, decision: str = Query(pattern="^(approved|rejected)$"), x_admin_token: str | None = Header(default=None)):
    require_admin(x_admin_token)
    with connect() as db:
        cur = db.execute("UPDATE listings SET status=? WHERE id=? AND status='pending'", (decision, listing_id))
        if cur.rowcount == 0:
            raise HTTPException(404, "Bekleyen ilan bulunamadı")
        return listing_dict(db.execute("SELECT * FROM listings WHERE id=?", (listing_id,)).fetchone())


@app.post("/admin/ingest/osym")
def ingest_osym(x_admin_token: str | None = Header(default=None)):
    """Collect candidate notices from the public ÖSYM index into the pending queue."""
    require_admin(x_admin_token)
    try:
        candidates = fetch_announcements()
    except Exception as exc:
        raise HTTPException(502, f"ÖSYM kaynağı şu anda okunamadı: {type(exc).__name__}") from exc

    inserted = 0
    skipped = 0
    checked = checked_at()
    with connect() as db:
        for item in candidates:
            exists = db.execute("SELECT 1 FROM listings WHERE source_url=? LIMIT 1", (item["source_url"],)).fetchone()
            if exists:
                skipped += 1
                continue
            db.execute("""INSERT INTO listings
                (title,institution,description,source_url,last_checked_at,status,source_name)
                VALUES(?,?,?,?,?,'pending',?)""",
                (item["title"], item["institution"], item["description"], item["source_url"], checked, item["source_name"]),
            )
            inserted += 1
    return {"source": "ÖSYM", "found": len(candidates), "inserted_pending": inserted,
            "duplicates_skipped": skipped, "approval_required": True}

@app.get("/users/{user_id}/favorites")
def get_favorites(user_id: str):
    # Development scaffold only: replace path-based identity with verified auth before production.
    with connect() as db:
        rows = db.execute("SELECT l.* FROM listings l JOIN favorites f ON f.listing_id=l.id WHERE f.user_id=? ORDER BY f.created_at DESC", (user_id,)).fetchall()
        return [listing_dict(row) for row in rows]


@app.post("/users/{user_id}/favorites/{listing_id}", response_model=FavoriteOut)
def add_favorite(user_id: str, listing_id: int):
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
        db.execute("INSERT OR IGNORE INTO favorites(user_id,listing_id) VALUES(?,?)", (user_id, listing_id))
        count = db.execute("SELECT COUNT(*) AS n FROM favorites WHERE user_id=?", (user_id,)).fetchone()["n"]
        return {"user_id": user_id, "listing_id": listing_id, "favorite_count": count}


@app.delete("/users/{user_id}/favorites/{listing_id}")
def remove_favorite(user_id: str, listing_id: int):
    with connect() as db:
        db.execute("DELETE FROM favorites WHERE user_id=? AND listing_id=?", (user_id, listing_id))
        return {"removed": True}
