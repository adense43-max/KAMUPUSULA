#!/usr/bin/env python3
"""Mirror Kariyer Kapisi public recruitment data for the KamuPusula API."""
import concurrent.futures
import json
import os
import sys
import time
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

API = "https://api.kariyerkapisi.gov.tr/api"
HEADERS = {
    "Content-Type": "application/json",
    "Origin": "https://kariyerkapisi.gov.tr",
    "Referer": "https://kariyerkapisi.gov.tr/isealim",
    "User-Agent": "KamuPusula-public-announcement-mirror/1.0",
    "Accept": "application/json, text/plain, */*",
}
MAX_BYTES = 24_000_000

def post(path, payload):
    body = json.dumps(payload).encode()
    last = None
    for attempt in range(4):
        req = urllib.request.Request(API + path, data=body, headers=HEADERS, method="POST")
        try:
            with urllib.request.urlopen(req, timeout=35) as response:
                raw = response.read(8_000_001)
            if len(raw) > 8_000_000:
                raise RuntimeError("API response exceeded 8 MB")
            return json.loads(raw.decode("utf-8-sig"))
        except Exception as exc:
            last = exc
            if attempt < 3:
                time.sleep(2 ** attempt)
    raise RuntimeError(f"{path} failed after retries: {last}")

def unwrap(value):
    if isinstance(value, dict):
        for key in ("data", "result", "response"):
            nested = value.get(key)
            if isinstance(nested, (dict, list)):
                return nested
    return value

def as_list(value):
    value = unwrap(value)
    if isinstance(value, list):
        return value
    if isinstance(value, dict):
        for key in ("searchIlan", "items", "data", "list", "result"):
            if isinstance(value.get(key), list):
                return value[key]
    return []

def fetch_one(listing):
    guid = str(listing.get("guid") or "").strip()
    if not guid:
        raise RuntimeError("listing without guid")
    detail = unwrap(post("/ilan/GetIlanPreviewPublic", {"ilanGuid": guid}))
    if not isinstance(detail, dict):
        raise RuntimeError(f"invalid detail payload for {guid}")
    positions = as_list(post("/altilan/GetAltIlanInfoByIlanIdPublic", {"ilanGuid": guid}))
    return {"listing": listing, "detail": detail, "positions": positions}

def main():
    response = unwrap(post("/ilan/GetIseAlimPage", {
        "krM_ID": 0, "searchText": "", "il": "0", "ilanTuru": "0"
    }))
    if not isinstance(response, dict) or not isinstance(response.get("searchIlan"), list):
        raise RuntimeError("unexpected Kariyer Kapisi listing response")
    rows = response["searchIlan"]
    total = response.get("totalCount", response.get("totalRecords", response.get("total", len(rows))))
    if not rows:
        raise RuntimeError("empty listing response; refusing to overwrite last known good feed")
    if len(rows) > 1200:
        raise RuntimeError(f"unexpected listing count: {len(rows)}")
    print(f"Public listing endpoint returned {len(rows)} records (reported total: {total})")
    records = [None] * len(rows)
    errors = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        futures = {pool.submit(fetch_one, row): i for i, row in enumerate(rows)}
        for future in concurrent.futures.as_completed(futures):
            index = futures[future]
            try:
                records[index] = future.result()
            except Exception as exc:
                errors.append(f"record {index}: {exc}")
                print(errors[-1], file=sys.stderr)
    if errors:
        raise RuntimeError(f"{len(errors)} detail fetch(es) failed; previous feed retained")
    feed = {
        "source": "Kariyer Kapısı",
        "fetched_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "total_count": int(total) if isinstance(total, (int, float)) else len(rows),
        "records": records,
    }
    encoded = json.dumps(feed, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    if len(encoded) > MAX_BYTES:
        raise RuntimeError(f"feed too large: {len(encoded)} bytes")
    target = Path("data/kariyer-kapisi-feed.json")
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(encoded)
    print(f"Feed saved: {len(records)} records, {len(encoded)} bytes")

if __name__ == "__main__":
    main()
