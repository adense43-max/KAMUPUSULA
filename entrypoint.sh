#!/bin/sh
set -eu

echo "[KamuPusula] Baslangic kontrolu basladi."

# Never allow a hosted deployment to silently create/use a new local SQLite DB.
# Production must use the existing Supabase PostgreSQL database.
python - <<'PY'
import os
import sys

database_url = os.getenv("DATABASE_URL", "").strip()
if not database_url:
    print("[KamuPusula] HATA: DATABASE_URL tanimli degil. Gregale Secrets bolumune mevcut Supabase DATABASE_URL degeri eklenmeli.", flush=True)
    sys.exit(20)
if not database_url.startswith(("postgres://", "postgresql://")):
    print("[KamuPusula] HATA: DATABASE_URL PostgreSQL adresi degil. Uygulama guvenlik icin baslatilmadi.", flush=True)
    sys.exit(21)
try:
    import psycopg
except Exception as exc:
    print(f"[KamuPusula] HATA: psycopg yuklenemedi: {type(exc).__name__}: {exc}", flush=True)
    sys.exit(22)
print("[KamuPusula] DATABASE_URL mevcut; PostgreSQL surucusu hazir. Gizli degerler yazdirilmadi.", flush=True)
PY

# Rewrite generated canonical URLs to this Cloud Run service URL.
# The SEO pages are built once during the image build, not on every cold start.
if [ -n "${SITE_URL:-}" ]; then
  export SITE_URL
  python - <<'PY'
import os
from pathlib import Path

root = Path(os.getenv("KAMUPUSULA_STATIC_DIR", "/app/public"))
site = os.environ["SITE_URL"].rstrip("/")
old = "https://kamupusula.onrender.com"
if root.is_dir():
    for path in root.rglob("*"):
        if path.is_file() and path.suffix.lower() in {".html", ".xml", ".txt"}:
            try:
                content = path.read_text(encoding="utf-8")
                updated = content.replace(old, site)
                if updated != content:
                    path.write_text(updated, encoding="utf-8")
            except (OSError, UnicodeError):
                pass
PY
fi

echo "[KamuPusula] API 0.0.0.0:${PORT:-8080} adresinde baslatiliyor."
exec uvicorn app.main:app --host 0.0.0.0 --port "${PORT:-8080}" --log-level info
