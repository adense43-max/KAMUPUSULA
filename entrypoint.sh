#!/bin/sh
set -eu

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

exec uvicorn app.main:app --host 0.0.0.0 --port "${PORT:-8080}"
