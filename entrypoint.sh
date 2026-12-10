#!/bin/sh
set -eu

PORT="${PORT:-8080}"
mkdir -p "${KAMUPUSULA_STATIC_DIR:-/app/public}"
export KAMUPUSULA_STATIC_DIR="${KAMUPUSULA_STATIC_DIR:-/app/public}"
export BUILD_API_URL="http://127.0.0.1:${PORT}"
export CLIENT_API_URL=""

uvicorn app.main:app --host 0.0.0.0 --port "${PORT}" &
server_pid=$!
cleanup() {
  kill "${server_pid}" 2>/dev/null || true
}
trap cleanup EXIT INT TERM

ready=0
attempt=0
while [ "$attempt" -lt 90 ]; do
  if python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:${PORT}/health', timeout=2).read()" >/dev/null 2>&1; then
    ready=1
    break
  fi
  attempt=$((attempt + 1))
  sleep 1
done

if [ "$ready" -ne 1 ]; then
  echo "KamuPusula API did not become healthy; static build cancelled." >&2
  exit 1
fi

# Generate crawlable listing/detail pages from the same database served by this API.
python /app/web/build.py

wait "$server_pid"
