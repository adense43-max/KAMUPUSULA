"""Discover official public-job announcement URLs.

Groq Browser Search is the preferred discovery provider. A keyless DuckDuckGo
HTML fallback is used only if Groq is unavailable. Every returned URL is still
restricted to trusted Turkish public domains and fetched/verified by the
HTML-only crawler in summary_queue before any listing field is accepted.
"""
import json
import os
import re
import xml.etree.ElementTree as ET
from html import unescape
from urllib.error import HTTPError, URLError
from urllib.parse import parse_qs, urlencode, urljoin, urlsplit
from urllib.request import Request, urlopen

from .ai_providers import _read_json_response, _safe_error, configured_providers


TRUSTED_SUFFIXES = ("gov.tr", "edu.tr", "bel.tr", "k12.tr")


def _filter_official_urls(candidates):
    urls = []
    for candidate in candidates:
        url = unescape(str(candidate or "").strip()).rstrip(".,;:!?)]}\"'")
        try:
            parsed = urlsplit(url)
            host = (parsed.hostname or "").lower().rstrip(".")
            trusted = any(host == suffix or host.endswith("." + suffix) for suffix in TRUSTED_SUFFIXES)
            if parsed.scheme == "https" and trusted and parsed.username is None and url not in urls:
                urls.append(url[:2000])
        except ValueError:
            continue
        if len(urls) >= 5:
            break
    return urls


def _generic_search_html(base_url, query, parameter, provider_name, timeout=8):
    url = base_url + "?" + urlencode({parameter: query, "hl": "tr", "num": 10})
    request = Request(
        url,
        headers={
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/131.0 Safari/537.36",
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "tr-TR,tr;q=0.9,en;q=0.7",
        },
    )
    try:
        with urlopen(request, timeout=timeout) as response:
            status = response.getcode()
            raw = response.read(500_000).decode("utf-8", "replace")
        if status != 200:
            return [], f"{provider_name} HTTP {status}"
        candidates = []
        for href in re.findall(r'href=["\']([^"\']+)', raw, flags=re.IGNORECASE):
            href = unescape(href)
            parsed = urlsplit(urljoin(base_url, href))
            if parsed.hostname and ("google." in parsed.hostname or "search.yahoo.com" in parsed.hostname):
                params = parse_qs(parsed.query)
                target = (params.get("q") or params.get("url") or params.get("RU") or [None])[0]
                if target:
                    candidates.append(unescape(target))
                    continue
            candidates.append(parsed.geturl())
        if not candidates:
            return [], f"{provider_name} sonuç vermedi veya otomatik erişimi engelledi"
        return candidates, None
    except (HTTPError, URLError, TimeoutError, ValueError) as exc:
        reason = getattr(exc, "reason", None)
        return [], f"{provider_name} araması başarısız: {type(exc).__name__}"+(f" ({str(reason)[:100]})" if reason else "")


def _google_candidates(listing, timeout=8):
    title = str(listing.get("title") or "").strip()[:250]
    institution = str(listing.get("institution") or "").strip()[:180]
    query = f'"{title}" {institution} (site:gov.tr OR site:edu.tr OR site:bel.tr OR site:k12.tr)'
    return _generic_search_html("https://www.google.com/search", query, "q", "Google", timeout)


def _yahoo_candidates(listing, timeout=8):
    title = str(listing.get("title") or "").strip()[:250]
    institution = str(listing.get("institution") or "").strip()[:180]
    query = f'"{title}" {institution} (site:gov.tr OR site:edu.tr OR site:bel.tr OR site:k12.tr)'
    return _generic_search_html("https://search.yahoo.com/search", query, "p", "Yahoo", timeout)


def _bing_rss_candidates(listing, timeout=12):
    title = str(listing.get("title") or "").strip()[:250]
    institution = str(listing.get("institution") or "").strip()[:180]
    query = f'"{title}" {institution} (site:gov.tr OR site:edu.tr OR site:bel.tr OR site:k12.tr)'
    url = "https://www.bing.com/search?" + urlencode({"q": query, "format": "rss", "count": 10})
    request = Request(
        url,
        headers={
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/131.0 Safari/537.36",
            "Accept": "application/rss+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "tr-TR,tr;q=0.9,en;q=0.7",
        },
    )
    try:
        with urlopen(request, timeout=timeout) as response:
            status = response.getcode()
            raw = response.read(500_000)
        if status != 200:
            return [], f"Bing RSS HTTP {status}"
        root = ET.fromstring(raw)
        candidates = [node.text.strip() for node in root.findall(".//item/link") if node.text]
        if not candidates:
            return [], "Bing RSS sonuç vermedi"
        return candidates, None
    except (HTTPError, URLError, TimeoutError, ValueError, ET.ParseError) as exc:
        reason = getattr(exc, "reason", None)
        return [], f"Bing RSS başarısız: {type(exc).__name__}"+(f" ({str(reason)[:100]})" if reason else "")


def _bing_candidates(listing, timeout=12):
    title = str(listing.get("title") or "").strip()[:250]
    institution = str(listing.get("institution") or "").strip()[:180]
    query = f'"{title}" {institution} (site:gov.tr OR site:edu.tr OR site:bel.tr OR site:k12.tr)'
    url = "https://www.bing.com/search?" + urlencode({"q": query, "count": 10})
    request = Request(
        url,
        headers={
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/131.0 Safari/537.36",
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "tr-TR,tr;q=0.9,en;q=0.7",
        },
    )
    try:
        with urlopen(request, timeout=timeout) as response:
            status = response.getcode()
            raw = response.read(500_000).decode("utf-8", "replace")
        if status != 200:
            return [], f"Bing HTTP {status}"
        blocks = re.findall(r'<li\b[^>]*class=["\'][^"\']*b_algo[^"\']*["\'][^>]*>[\s\S]*?</li>', raw, flags=re.IGNORECASE)
        candidates = []
        for block in blocks[:20]:
            match = re.search(r'<h2[^>]*>\s*<a[^>]*href=["\']([^"\']+)', block, flags=re.IGNORECASE)
            if match:
                candidates.append(unescape(match.group(1)))
        if not candidates:
            return [], "Bing sonuç vermedi veya otomatik erişimi engelledi"
        return candidates, None
    except (HTTPError, URLError, TimeoutError, ValueError) as exc:
        reason = getattr(exc, "reason", None)
        return [], f"Bing araması başarısız: {type(exc).__name__}"+(f" ({str(reason)[:100]})" if reason else "")


def _duckduckgo_candidates(listing, timeout=12):
    title = str(listing.get("title") or "").strip()[:250]
    institution = str(listing.get("institution") or "").strip()[:180]
    query = f'"{title}" {institution} (site:gov.tr OR site:edu.tr OR site:bel.tr OR site:k12.tr)'
    request = Request(
        "https://html.duckduckgo.com/html/",
        data=urlencode({"q": query, "kl": "tr-tr"}).encode("utf-8"),
        headers={
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/131.0 Safari/537.36",
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "tr-TR,tr;q=0.9,en;q=0.7",
            "Content-Type": "application/x-www-form-urlencoded",
        },
        method="POST",
    )
    try:
        with urlopen(request, timeout=timeout) as response:
            status = response.getcode()
            raw = response.read(500_000).decode("utf-8", "replace")
        if status != 200:
            return [], f"DuckDuckGo HTTP {status}"
        blocks = re.findall(
            r'<a\b[^>]*class=["\'][^"\']*result__a[^"\']*["\'][^>]*>[\s\S]*?</a>',
            raw,
            flags=re.IGNORECASE,
        )
        candidates = []
        for block in blocks[:20]:
            match = re.search(r'href=["\']([^"\']+)', block, flags=re.IGNORECASE)
            if not match:
                continue
            href = unescape(match.group(1))
            parsed = urlsplit(urljoin("https://duckduckgo.com", href))
            redirect = parse_qs(parsed.query).get("uddg") or []
            candidate = unescape(redirect[0]) if redirect else parsed.geturl()
            candidates.append(candidate)
        if not candidates:
            return [], "DuckDuckGo sonuç vermedi veya otomatik erişimi engelledi"
        return candidates, None
    except (HTTPError, URLError, TimeoutError, ValueError) as exc:
        reason = getattr(exc, "reason", None)
        return [], f"DuckDuckGo araması başarısız: {type(exc).__name__}"+(f" ({str(reason)[:100]})" if reason else "")


def discover_official_sources(listing, timeout=45):
    """Use Exa to search and extract official page text in one request."""
    try:
        from .secret_store import get_provider_api_key
        api_key = get_provider_api_key("exa")
    except Exception:
        api_key = os.getenv("EXA_API_KEY", "").strip()
    if not api_key:
        return [], "Exa API anahtarı kayıtlı değil"
    title = str(listing.get("title") or "").strip()[:250]
    institution = str(listing.get("institution") or "").strip()[:180]
    payload = {
        "query": f'"{title}" "{institution}" Türkiye kamu personel alımı resmî duyuru',
        "type": "auto",
        "numResults": 8,
        "includeDomains": ["*.gov.tr", "*.edu.tr", "*.bel.tr", "*.k12.tr"],
        "contents": {"text": {"maxCharacters": 12000}}
    }
    request = Request(
        "https://api.exa.ai/search",
        data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        headers={"x-api-key": api_key, "Content-Type": "application/json", "Accept": "application/json"},
        method="POST",
    )
    try:
        body = _read_json_response(request, timeout)
        sources = []
        seen = set()
        for result in body.get("results", []):
            official = _filter_official_urls([result.get("url")])
            text = str(result.get("text") or "").strip()
            if not official or not text or official[0] in seen:
                continue
            seen.add(official[0])
            sources.append({"url": official[0], "title": str(result.get("title") or "")[:300],
                            "text": text[:12000]})
        return sources, None if sources else "Exa resmî alan adlarında metin içeren sonuç bulamadı"
    except (HTTPError, URLError, TimeoutError, KeyError, TypeError, ValueError) as exc:
        return [], _safe_error("Exa arama", exc)


def discover_official_urls(listing, timeout=45):
    """Discover official links without Groq Browser Search (blocked in production)."""
    extracted, exa_error = discover_official_sources(listing, timeout=timeout)
    urls = _filter_official_urls([item.get("url") for item in extracted])
    if urls:
        return urls, None
    fallback_errors = []
    if exa_error:
        fallback_errors.append(exa_error)
    for provider_name, provider in (
        ("Bing RSS", _bing_rss_candidates),
        ("Bing", _bing_candidates),
        ("Google", _google_candidates),
        ("Yahoo", _yahoo_candidates),
        ("DuckDuckGo", _duckduckgo_candidates),
    ):
        candidates, provider_error = provider(listing)
        urls = _filter_official_urls(candidates)
        if urls:
            return urls, None
        fallback_errors.append(provider_error or f"{provider_name} resmî bağlantı bulamadı")
    return [], "; ".join(fallback_errors) or "Resmî kaynak bulunamadı"
