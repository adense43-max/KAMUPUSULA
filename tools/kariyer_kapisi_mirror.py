#!/usr/bin/env python3
"""Fetch public Kariyer Kapisi listings and securely ingest them into KamuPusula."""
import concurrent.futures
import json
import os
import sys
import time
import urllib.parse
import urllib.request

API = "https://api.kariyerkapisi.gov.tr/api"
KAMUPUSULA_INGEST = "https://kamupusula-api.onrender.com/ingest/kariyer-kapisi/github-actions"
OIDC_AUDIENCE = "kamupusula-kariyer-ingest"
HEADERS = {
    "Content-Type": "application/json",
    "Origin": "https://kariyerkapisi.gov.tr",
    "Referer": "https://kariyerkapisi.gov.tr/isealim",
    "User-Agent": "KamuPusula-public-announcement-mirror/1.0",
    "Accept": "application/json, text/plain, */*",
}

def request_json(url, payload=None, headers=None, timeout=35):
    data = json.dumps(payload, ensure_ascii=False).encode("utf-8") if payload is not None else None
    req = urllib.request.Request(url, data=data, headers=headers or {}, method="POST" if data is not None else "GET")
    with urllib.request.urlopen(req, timeout=timeout) as response:
        raw = response.read(25_000_001)
    if len(raw) > 25_000_000:
        raise RuntimeError("response exceeded 25 MB")
    return json.loads(raw.decode("utf-8-sig"))

def post_source(path, payload):
    last = None
    for attempt in range(4):
        try:
            return request_json(API + path, payload, HEADERS)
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
    detail = unwrap(post_source("/ilan/GetIlanPreviewPublic", {"ilanGuid": guid}))
    if not isinstance(detail, dict):
        raise RuntimeError(f"invalid detail payload for {guid}")
    positions = as_list(post_source("/altilan/GetAltIlanInfoByIlanIdPublic", {"ilanGuid": guid}))
    return {"listing": listing, "detail": detail, "positions": positions}

def get_github_oidc_token():
    url = os.environ.get("ACTIONS_ID_TOKEN_REQUEST_URL", "")
    request_token = os.environ.get("ACTIONS_ID_TOKEN_REQUEST_TOKEN", "")
    if not url or not request_token:
        raise RuntimeError("GitHub Actions OIDC permission is unavailable")
    separator = "&" if "?" in url else "?"
    url += separator + urllib.parse.urlencode({"audience": OIDC_AUDIENCE})
    result = request_json(url, headers={"Authorization": "Bearer " + request_token, "Accept": "application/json"}, timeout=15)
    token = result.get("value") if isinstance(result, dict) else None
    if not token:
        raise RuntimeError("GitHub did not issue an OIDC token")
    return token

def main():
    response = unwrap(post_source("/ilan/GetIseAlimPage", {
        "krM_ID": 0, "searchText": "", "il": "0", "ilanTuru": "0"
    }))
    if not isinstance(response, dict) or not isinstance(response.get("searchIlan"), list):
        raise RuntimeError("unexpected Kariyer Kapisi listing response")
    rows = response["searchIlan"]
    total = response.get("totalCount", response.get("totalRecords", response.get("total", len(rows))))
    if not rows:
        raise RuntimeError("empty listing response; no empty scan will be imported")
    if len(rows) > 1200:
        raise RuntimeError(f"unexpected listing count: {len(rows)}")
    print(f"Kariyer Kapisi returned {len(rows)} public records (reported total: {total})")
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
        raise RuntimeError(f"{len(errors)} listing detail fetch(es) failed; refusing partial import")
    payload = json.dumps({"records": records}, ensure_ascii=False).encode("utf-8")
    if len(payload) > 24_000_000:
        raise RuntimeError(f"ingest payload too large: {len(payload)} bytes")
    token = get_github_oidc_token()
    result = request_json(
        KAMUPUSULA_INGEST,
        {"records": records},
        {"Content-Type": "application/json", "Authorization": "Bearer " + token,
         "User-Agent": "KamuPusula-GitHub-Actions/1.0"},
        timeout=120,
    )
    print(json.dumps(result, ensure_ascii=False))
    print("Import finished. Listings are in the admin review queue, not auto-published.")

if __name__ == "__main__":
    main()
