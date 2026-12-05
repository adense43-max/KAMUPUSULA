#!/usr/bin/env python3
"""Notify Google's Indexing API about changed/removed KamuPusula JobPosting pages.

Requires GOOGLE_INDEXING_SERVICE_ACCOUNT_JSON (service-account JSON contents).
State is stored outside the repository by the scheduled GitHub Actions cache.
"""
import hashlib
import json
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

BASE = os.getenv("SITE_URL", "https://kamupusula.onrender.com").rstrip("/")
SITEMAP = BASE + "/sitemap.xml"
STATE_PATH = Path(os.getenv("INDEXING_STATE_PATH", ".indexing_state.json"))
MAX_NOTIFICATIONS = 180
INDEXING_ENDPOINT = "https://indexing.googleapis.com/v3/urlNotifications:publish"


def request(url, data=None, headers=None, timeout=30):
    req = urllib.request.Request(url, data=data, headers=headers or {})
    return urllib.request.urlopen(req, timeout=timeout)


def has_job_posting(html):
    scripts = re.findall(r"<script[^>]+type=['\\\"]application/ld\\+json['\\\"][^>]*>(.*?)</script>", html, re.I | re.S)
    for raw in scripts:
        try:
            obj = json.loads(raw.replace("<\\/", "</"))
        except Exception:
            continue
        stack = obj if isinstance(obj, list) else [obj]
        while stack:
            node = stack.pop()
            if isinstance(node, dict):
                types = node.get("@type", [])
                if types == "JobPosting" or (isinstance(types, list) and "JobPosting" in types):
                    return raw.strip()
                graph = node.get("@graph")
                if isinstance(graph, list):
                    stack.extend(graph)
    return None


def get_job_pages():
    with request(SITEMAP, headers={"User-Agent": "KamuPusulaIndexing/1.0"}) as response:
        root = ET.fromstring(response.read())
    ns = {"sm": "http://www.sitemaps.org/schemas/sitemap/0.9"}
    urls = [node.text.strip() for node in root.findall(".//sm:loc", ns) if node.text]
    result, unavailable = {}, set()
    for url in urls:
        if "/ilan/" not in urllib.parse.urlparse(url).path:
            continue
        try:
            with request(url, headers={"User-Agent": "KamuPusulaIndexing/1.0"}) as response:
                html = response.read().decode("utf-8", "replace")
            schema = has_job_posting(html)
            if schema:
                result[url] = hashlib.sha256(schema.encode("utf-8")).hexdigest()
            else:
                unavailable.add(url)
        except urllib.error.HTTPError as exc:
            if exc.code == 404 or exc.code == 410:
                unavailable.add(url)
            else:
                print(f"Geçici HTTP hatası, sonraki çalışmaya bırakıldı: {url} ({exc.code})")
        except Exception as exc:
            print(f"Geçici erişim hatası, sonraki çalışmaya bırakıldı: {url} ({exc})")
    return result, unavailable


def main():
    raw_credentials = os.getenv("GOOGLE_INDEXING_SERVICE_ACCOUNT_JSON", "").strip()
    if not raw_credentials:
        print("Google Indexing API beklemede: GOOGLE_INDEXING_SERVICE_ACCOUNT_JSON GitHub Actions secret olarak tanımlı değil.")
        return 0
    try:
        from google.oauth2 import service_account
        from google.auth.transport.requests import AuthorizedSession
        info = json.loads(raw_credentials)
        credentials = service_account.Credentials.from_service_account_info(
            info, scopes=["https://www.googleapis.com/auth/indexing"]
        )
        session = AuthorizedSession(credentials)
    except Exception as exc:
        print(f"Servis hesabı kimlik bilgileri okunamadı: {exc}", file=sys.stderr)
        return 2

    try:
        previous = json.loads(STATE_PATH.read_text("utf-8")) if STATE_PATH.exists() else {}
        if not isinstance(previous, dict):
            previous = {}
    except Exception:
        previous = {}

    current, unavailable = get_job_pages()
    notifications = []
    for url, digest in current.items():
        if previous.get(url) != digest:
            notifications.append((url, "URL_UPDATED", digest))
    for url in previous:
        if url not in current and url not in unavailable:
            notifications.append((url, "URL_DELETED", None))
    for url in unavailable:
        if url in previous:
            notifications.append((url, "URL_DELETED", None))

    if len(notifications) > MAX_NOTIFICATIONS:
        print(f"Uyarı: {len(notifications)} bildirim bulundu; günlük kota güvenliği için ilk {MAX_NOTIFICATIONS} tanesi gönderilecek.")
        notifications = notifications[:MAX_NOTIFICATIONS]

    next_state = dict(previous)
    succeeded = 0
    for url, event, digest in notifications:
        payload = json.dumps({"url": url, "type": event}).encode("utf-8")
        try:
            response = session.post(INDEXING_ENDPOINT, data=payload, headers={"Content-Type": "application/json"}, timeout=30)
            if response.status_code < 300:
                if event == "URL_UPDATED":
                    next_state[url] = digest
                else:
                    next_state.pop(url, None)
                succeeded += 1
            else:
                print(f"Google API {response.status_code}: {url} - {response.text[:300]}")
        except Exception as exc:
            print(f"Bildirim gönderilemedi: {url} - {exc}")

    STATE_PATH.write_text(json.dumps(next_state, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Google Indexing API: {succeeded}/{len(notifications)} bildirim başarılı; izlenen JobPosting sayfası: {len(next_state)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
