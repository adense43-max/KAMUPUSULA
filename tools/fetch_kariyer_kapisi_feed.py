#!/usr/bin/env python3
"""Fetch public Kariyer Kapısı announcements for the KamuPusula mirror feed."""
import concurrent.futures
import json
import re
import sys
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

API = "https://api.kariyerkapisi.gov.tr/api"
SITE = "https://kariyerkapisi.gov.tr"
HEADERS = {
    "Content-Type": "application/json",
    "Origin": SITE,
    "Referer": SITE + "/isealim",
    "User-Agent": "Mozilla/5.0 (compatible; KamuPusulaPublicNoticeCollector/1.0)",
    "Accept": "application/json, text/plain, */*",
    "Accept-Language": "tr-TR,tr;q=0.9",
}
session = requests.Session()
session.headers.update(HEADERS)
retry = Retry(total=3, connect=3, read=2, backoff_factor=1,
              status_forcelist=(429, 500, 502, 503, 504),
              allowed_methods=frozenset(["POST"]))
session.mount("https://", HTTPAdapter(max_retries=retry))


def post(path, payload):
    response = session.post(API + path, json=payload, timeout=(12, 35))
    response.raise_for_status()
    if len(response.content) > 8_000_000:
        raise RuntimeError("Kariyer Kapısı API response too large: " + path)
    return response.json() if response.content else None


def unwrap(value):
    if isinstance(value, dict):
        for key in ("data", "result", "response"):
            nested = value.get(key)
            if isinstance(nested, (dict, list)):
                return nested
    return value


def active(row):
    raw = row.get("bitTarih") if isinstance(row, dict) else None
    if not raw:
        return True
    try:
        end = datetime.fromisoformat(str(raw).replace("Z", "+00:00"))
        tz = ZoneInfo("Europe/Istanbul")
        if end.tzinfo is None:
            end = end.replace(tzinfo=tz)
        else:
            end = end.astimezone(tz)
        end = end.replace(hour=23, minute=59, second=59, microsecond=999999)
        return end >= datetime.now(tz)
    except ValueError:
        return True


def fetch_one(row):
    guid = str(row.get("guid") or "").strip()
    if not guid:
        return {"listing": row, "detail": {}, "positions": []}
    detail = {}
    positions = []
    try:
        detail = unwrap(post("/ilan/GetIlanPreviewPublic", {"ilanGuid": guid})) or {}
        if not isinstance(detail, dict):
            detail = {}
    except Exception as exc:
        print("Detail fetch warning", guid, str(exc)[:180], file=sys.stderr)
    try:
        positions = unwrap(post("/altilan/GetAltIlanInfoByIlanIdPublic", {"ilanGuid": guid})) or []
        if not isinstance(positions, list):
            positions = []
    except Exception as exc:
        print("Position fetch warning", guid, str(exc)[:180], file=sys.stderr)
    return {"listing": row, "detail": detail, "positions": positions}


def main():
    response = unwrap(post("/ilan/GetIseAlimPage", {
        "krM_ID": 0, "searchText": "", "il": "0", "ilanTuru": "0"
    }))
    if not isinstance(response, dict) or not isinstance(response.get("searchIlan"), list):
        raise RuntimeError("Kariyer Kapısı did not return the expected public searchIlan list")
    all_rows = response["searchIlan"]
    rows = [row for row in all_rows if isinstance(row, dict) and active(row)]
    if len(rows) > 1200:
        rows = rows[:1200]
    print(f"Public list returned {len(all_rows)} records; {len(rows)} active records will be mirrored.")
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        records = list(pool.map(fetch_one, rows))
    feed = {
        "source": "Kariyer Kapısı",
        "source_url": SITE + "/isealim",
        "fetched_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "total_count": next((response.get(k) for k in
                             ("totalCount", "totalRecords", "total", "count", "kayitSayisi")
                             if isinstance(response.get(k), int)), len(all_rows)),
        "active_count": len(rows),
        "records": records,
    }
    with open("/tmp/kariyer-kapisi-feed.json", "w", encoding="utf-8") as f:
        json.dump(feed, f, ensure_ascii=False, separators=(",", ":"))
    print(f"Feed ready: {len(records)} records, {__import__('os').path.getsize('/tmp/kariyer-kapisi-feed.json')} bytes")


if __name__ == "__main__":
    main()
