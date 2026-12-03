import os
from contextlib import asynccontextmanager
from fastapi import FastAPI, Header, HTTPException, Query
from .db import connect, init_db
from .schemas import ListingCreate, ListingOut, FavoriteOut

ADMIN_TOKEN = os.getenv("KAMUPUSULA_ADMIN_TOKEN")

@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    yield

app = FastAPI(title="KamuPusula API", version="0.1.0", lifespan=lifespan)

def require_admin(token: str | None):
    if not ADMIN_TOKEN:
        raise HTTPException(503, "Yönetici erişimi yapılandırılmamış")
    if token != ADMIN_TOKEN:
        raise HTTPException(401, "Yetkisiz yönetici erişimi")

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
        return [dict(row) for row in db.execute(sql, args).fetchall()]

@app.post("/admin/listings", response_model=ListingOut, status_code=201)
def submit_listing(payload: ListingCreate, x_admin_token: str | None = Header(default=None)):
    require_admin(x_admin_token)
    with connect() as db:
        cur = db.execute("INSERT INTO listings(title,institution,description,source_url,last_checked_at,deadline,status) VALUES(?,?,?,?,?,?,'pending')",
            (payload.title, payload.institution, payload.description, str(payload.source_url), payload.last_checked_at, payload.deadline))
        row = db.execute("SELECT * FROM listings WHERE id=?", (cur.lastrowid,)).fetchone()
        return dict(row)

@app.get("/admin/listings/pending", response_model=list[ListingOut])
def pending_listings(x_admin_token: str | None = Header(default=None)):
    require_admin(x_admin_token)
    with connect() as db:
        return [dict(r) for r in db.execute("SELECT * FROM listings WHERE status='pending' ORDER BY id").fetchall()]

@app.post("/admin/listings/{listing_id}/decision", response_model=ListingOut)
def decide_listing(listing_id: int, decision: str = Query(pattern="^(approved|rejected)$"), x_admin_token: str | None = Header(default=None)):
    require_admin(x_admin_token)
    with connect() as db:
        cur = db.execute("UPDATE listings SET status=? WHERE id=? AND status='pending'", (decision, listing_id))
        if cur.rowcount == 0:
            raise HTTPException(404, "Bekleyen ilan bulunamadı")
        return dict(db.execute("SELECT * FROM listings WHERE id=?", (listing_id,)).fetchone())

@app.get("/users/{user_id}/favorites")
def get_favorites(user_id: str):
    # Development scaffold only: replace path-based identity with verified auth before production.
    with connect() as db:
        rows = db.execute("SELECT l.* FROM listings l JOIN favorites f ON f.listing_id=l.id WHERE f.user_id=? ORDER BY f.created_at DESC", (user_id,)).fetchall()
        return [dict(r) for r in rows]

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
