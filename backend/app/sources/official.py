"""Single-source ilan.gov.tr Personel Alımı collector.

Reads only the public Personel Alımı category, newest-first. Every discovered
notice is stored as pending; a human administrator must verify and approve it.
"""
import re
import json
from datetime import datetime, timezone
from html.parser import HTMLParser
from urllib.parse import urljoin, urlparse, urlencode, unquote
from urllib.request import Request, build_opener, HTTPCookieProcessor
from http.cookiejar import CookieJar

BASE_URL = "https://www.ilan.gov.tr/ilan/tum-ilanlar/personel-alimi"
API_URL = "https://www.ilan.gov.tr/api/api/services/app/Ad/AdsByFilter"
_COOKIE_JAR = CookieJar()
_SESSION = build_opener(HTTPCookieProcessor(_COOKIE_JAR))
_SESSION_READY = False
PAGE_SIZE = 50
MAX_TOTAL = 500
USER_AGENT = "KamuPusula/0.4 (+public ilan.gov.tr personnel notice monitoring)"
_LAST_STATUS = {}

SOURCES = {
    "ILAN_GOV": {
        "name": "ilan.gov.tr – Personel Alımı",
        "url": BASE_URL + "?currentPage=1&order=desc&field=publish_time&ats=5",
        "mode": "active",
    }
}


class _Links(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.links = []
        self.href = None
        self.parts = []

    def handle_starttag(self, tag, attrs):
        if tag.lower() == "a":
            self.href = dict(attrs).get("href")
            self.parts = []

    def handle_data(self, data):
        if self.href is not None:
            self.parts.append(data)

    def handle_endtag(self, tag):
        if tag.lower() == "a" and self.href is not None:
            self.links.append((self.href, " ".join(" ".join(self.parts).split())))
            self.href = None
            self.parts = []


class _PageText(HTMLParser):
    BLOCKS = {"title", "h1", "h2", "h3", "p", "li", "td", "th", "strong", "b"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.blocks = []
        self.tag = None
        self.parts = []

    def handle_starttag(self, tag, attrs):
        tag = tag.lower()
        if tag in self.BLOCKS:
            self._finish()
            self.tag = tag
            self.parts = []

    def handle_data(self, data):
        if self.tag:
            self.parts.append(data)

    def handle_endtag(self, tag):
        if self.tag == tag.lower():
            self._finish()

    def _finish(self):
        value = " ".join(" ".join(self.parts).split())
        if value:
            self.blocks.append((self.tag, value))
        self.tag = None
        self.parts = []


def page_url(page: int = 1) -> str:
    return BASE_URL + "?" + urlencode({
        "currentPage": page,
        "order": "desc",
        "field": "publish_time",
        "ats": "5",
    })


def _get(url: str, timeout: int = 18, limit: int = 2_500_000) -> str:
    parsed = urlparse(url)
    if parsed.scheme != "https" or parsed.hostname != "www.ilan.gov.tr":
        raise ValueError("Yalnızca ilan.gov.tr HTTPS sayfaları okunabilir")
    request = Request(url, headers={"User-Agent": USER_AGENT})
    with _SESSION.open(request, timeout=timeout) as response:
        final = urlparse(response.geturl())
        if response.status != 200 or final.scheme != "https" or final.hostname != parsed.hostname:
            raise RuntimeError("ilan.gov.tr yanıtı veya yönlendirmesi doğrulanamadı")
        if "html" not in response.headers.get("Content-Type", "").lower():
            raise RuntimeError("ilan.gov.tr sayfası HTML değil")
        return response.read(limit).decode("utf-8", errors="replace")


def _is_detail_url(url: str) -> bool:
    parsed = urlparse(url)
    legacy_detail = parsed.path.startswith("/ilan/kurum-ilanlari") and bool(parsed.query)
    canonical_detail = bool(re.match(r"^/ilan/\d+(?:/[^/]+)?/?$", parsed.path))
    return (
        parsed.scheme == "https"
        and parsed.hostname == "www.ilan.gov.tr"
        and (legacy_detail or canonical_detail)
    )


def _institution_from(blocks: list[tuple[str, str]]) -> str:
    patterns = (
        r".{2,150}(?:Üniversitesi|Üniversite Rektörlüğü|Belediye Başkanlığı|"
        r"Genel Müdürlüğü|Bakanlığı|Başkanlığı|Kaymakamlığı|Valiliği|"
        r"İl Müdürlüğü|Müdürlüğü|Rektörlüğü)$"
    )
    values = [value.strip(" :-") for _, value in blocks]
    for index, candidate in enumerate(values):
        if re.search(r"^İlan Sahibi$", candidate, re.IGNORECASE) and index + 1 < len(values):
            owner = values[index + 1]
            if len(owner) >= 3 and owner.casefold() not in {"ilan sahibi", "personel alımı"}:
                return owner[:180]
    for candidate in values:
        if re.search(patterns, candidate, re.IGNORECASE):
            return candidate[:180]
    return "İlan sahibi kurum incelemede doğrulanacak"



def _read_public_pdf(url: str) -> str:
    parsed = urlparse(url)
    if parsed.scheme != "https" or parsed.hostname not in {"www.ilan.gov.tr", "ilan.gov.tr"}:
        return ""
    request = Request(url, headers={"User-Agent": USER_AGENT})
    with _SESSION.open(request, timeout=25) as response:
        final = urlparse(response.geturl())
        if response.status != 200 or final.scheme != "https" or final.hostname != parsed.hostname:
            return ""
        data = response.read(12_000_000)
        content_type = response.headers.get("Content-Type", "").lower()
    if "pdf" not in content_type and not data.startswith(b"%PDF"):
        return ""
    from io import BytesIO
    from pypdf import PdfReader
    reader = PdfReader(BytesIO(data))
    return "\n".join((page.extract_text() or "") for page in reader.pages[:80])[:120_000]


def _extract_pdf_rules(text: str) -> dict:
    rules = {}
    types = sorted(set(re.findall(r"\bKPSS\s*(?:puan türü\s*)?[:：-]?\s*(P\d{1,3})\b", text, re.IGNORECASE)))
    if types:
        rules["kpss_score_types"] = [value.upper() for value in types]
    values = re.findall(r"(?:en az|asgari|minimum|taban)\s*(?:KPSS\s*)?(?:puanı?\s*)?[:：-]?\s*(\d{2}(?:[.,]\d{1,2})?)", text, re.IGNORECASE)
    valid = [float(value.replace(",", ".")) for value in values if 50 <= float(value.replace(",", ".")) <= 100]
    if valid:
        rules["kpss_min_score"] = max(valid)
    levels = []
    for label in ("Lise", "Ortaöğretim", "Ön lisans", "Önlisans", "Lisans"):
        if label.casefold() in text.casefold():
            levels.append(label)
    if levels:
        rules["education_levels"] = sorted(set(levels))
    return rules

def _detail_candidate(url: str, card_title: str) -> dict:
    title = card_title.strip() or "ilan.gov.tr personel alımı ilanı"
    institution = "İlan sahibi kurum incelemede doğrulanacak"
    description = (
        "ilan.gov.tr Personel Alımı kategorisinden otomatik tespit edildi. "
        "İlan sahibi, pozisyon, kontenjan, başvuru tarihleri ve şartlar yönetici "
        "tarafından resmî ilan metninden doğrulanmalıdır."
    )
    pdf_url = None
    eligibility_rules = {}
    try:
        html = _get(url)
        parser = _PageText()
        parser.feed(html)
        links = _Links()
        links.feed(html)
        for href, label in links.links:
            if href and (".pdf" in href.lower() or "pdf" in label.casefold() or "belgeyi indir" in label.casefold()):
                candidate = urljoin(url, href)
                parsed_pdf = urlparse(candidate)
                if parsed_pdf.scheme == "https" and parsed_pdf.hostname in {"www.ilan.gov.tr", "ilan.gov.tr"}:
                    pdf_url = candidate
                    break
        blocks = parser.blocks
        headings = [value for tag, value in blocks if tag in {"h1", "h2", "title"}]
        if headings:
            title = headings[0][:240]
        institution = _institution_from(blocks)
        excerpt = " ".join(value for _, value in blocks[:18])
        if excerpt:
            description = (excerpt[:1800] + " ") + (
                " | Otomatik önizleme; tüm bilgiler yönetici tarafından doğrulanmalıdır."
            )
        if pdf_url:
            try:
                eligibility_rules = _extract_pdf_rules(_read_public_pdf(pdf_url))
            except Exception:
                eligibility_rules = {}
    except Exception as exc:
        description += f" Detay sayfası bu taramada okunamadı ({type(exc).__name__}); bağlantı inceleme için saklandı."
    return {
        "title": title[:240],
        "institution": institution,
        "description": description[:10000],
        "source_url": url,
        "source_name": SOURCES["ILAN_GOV"]["name"],
        "pdf_url": pdf_url,
        "eligibility_rules": eligibility_rules,
    }


def _xsrf_token() -> str | None:
    cookie = next((item for item in _COOKIE_JAR if item.name.lower() == "xsrf-token"), None)
    return unquote(cookie.value) if cookie else None


def _api_post(page: int) -> dict:
    """Use the documented API route with a normal public-page cookie session."""
    global _SESSION_READY
    body = {
        "keys": {"txv": [73], "currentPage": [page]},
        "sorting": "publish_time desc",
        "skipCount": (page - 1) * PAGE_SIZE,
        "maxResultCount": PAGE_SIZE,
    }
    errors = []
    headers = {
        "User-Agent": USER_AGENT,
        "Accept": "text/plain",
        "Accept-Language": "tr-TR,tr;q=0.9,en;q=0.8",
        "Origin": "https://www.ilan.gov.tr",
        "Referer": page_url(page),
    }
    # Visit the public category page first to receive ordinary session cookies.
    # This does not attempt to bypass CAPTCHA or any access-control measure.
    if not _SESSION_READY:
        try:
            landing = Request(page_url(1), headers={
                "User-Agent": USER_AGENT,
                "Accept": "text/html,application/xhtml+xml",
                "Accept-Language": headers["Accept-Language"],
            })
            with _SESSION.open(landing, timeout=25) as response:
                if response.status == 200:
                    _SESSION_READY = True
                else:
                    errors.append(f"Kategori sayfası: HTTP {response.status}")
        except Exception as exc:
            from urllib.error import HTTPError
            if isinstance(exc, HTTPError):
                errors.append(f"Kategori sayfası: HTTP {exc.code} {exc.reason}")
            else:
                errors.append(f"Kategori sayfası: {type(exc).__name__}: {exc}")
    xsrf = _xsrf_token()
    if xsrf:
        headers["X-XSRF-TOKEN"] = xsrf
    request = Request(
        API_URL,
        data=json.dumps(body).encode("utf-8"),
        headers={**headers, "Content-Type": "application/json-patch+json"},
        method="POST",
    )
    try:
        with _SESSION.open(request, timeout=30) as response:
            status = getattr(response, "status", 200)
            if status != 200:
                raise RuntimeError(f"HTTP {status}")
            raw = response.read(5_000_000)
        payload = json.loads(raw.decode("utf-8", errors="replace"))
        if not isinstance(payload, dict) or not isinstance(payload.get("result"), dict):
            raise RuntimeError("API yanıtında result nesnesi yok")
        result = payload["result"]
        rows = result.get("ads")
        if rows is None:
            rows = result.get("items")
        if rows is None:
            rows = result.get("data")
        if not isinstance(rows, list):
            raise RuntimeError(
                "API ilan listesi alanı bulunamadı; result alanları: "
                + ", ".join(sorted(str(key) for key in result.keys())[:20])
            )
        result["ads"] = rows
        return result
    except Exception as exc:
        from urllib.error import HTTPError
        if isinstance(exc, HTTPError):
            detail = f"HTTP {exc.code} {exc.reason}"
            try:
                body_text = exc.read(500).decode("utf-8", errors="replace").strip()
                if body_text:
                    detail += f" — {body_text[:300]}"
            except Exception:
                pass
        else:
            detail = f"{type(exc).__name__}: {exc}"
        errors.append(f"{API_URL}: {detail}")
    raise RuntimeError("ilan.gov.tr API isteği başarısız. " + " | ".join(errors)[:1200])


def _api_item_candidate(item: dict) -> dict | None:
    url_str = str(item.get("urlStr") or "").strip()
    if not url_str:
        return None
    url = urljoin("https://www.ilan.gov.tr", url_str)
    if not _is_detail_url(url):
        return None
    ad_no = str(item.get("adNo") or "").strip()
    title = str(item.get("title") or "ilan.gov.tr personel alımı ilanı").strip()
    institution = str(item.get("advertiserName") or "İlan sahibi kurum incelemede doğrulanacak").strip()
    city = str(item.get("addressCityName") or "").strip() or None
    publish_date = str(item.get("publishStartDate") or "").strip()
    source_name = str(item.get("adSourceName") or "").strip()
    filters = item.get("adTypeFilters") or []
    filter_text = " | ".join(
        f"{x.get('key')}: {x.get('value')}" for x in filters
        if isinstance(x, dict) and x.get("key") and x.get("value")
    )
    details = [
        f"İlan No: {ad_no}" if ad_no else "",
        f"Yayın tarihi: {publish_date}" if publish_date else "",
        f"İlan bilgileri: {filter_text}" if filter_text else "",
    ]
    description = " | ".join(x for x in details if x)
    description += (
        " | İlan.gov.tr API liste kaydı. Tam şartlar ve PDF, resmî ilan bağlantısından "
        "yönetici tarafından kontrol edilmelidir."
    )
    return {
        "title": title[:240],
        "institution": institution[:180],
        "city": city,
        "description": description[:10000],
        "source_url": url,
        "source_name": SOURCES["ILAN_GOV"]["name"],
        "pdf_url": None,
        "eligibility_rules": {},
        "published_at": publish_date or None,
        "ad_no": ad_no or None,
        "ad_source_name": source_name or None,
    }


def _get_sitemap_xml(url: str) -> bytes:
    parsed = urlparse(url)
    if parsed.scheme != "https" or parsed.hostname != "www.ilan.gov.tr":
        raise ValueError("Yalnızca ilan.gov.tr site haritası okunabilir")
    request = Request(url, headers={"User-Agent": USER_AGENT, "Accept": "application/xml,text/xml,*/*"})
    with _SESSION.open(request, timeout=30) as response:
        final = urlparse(response.geturl())
        if response.status != 200 or final.scheme != "https" or final.hostname != parsed.hostname:
            raise RuntimeError(f"Site haritası yanıtı doğrulanamadı: HTTP {response.status}")
        data = response.read(12_000_000)
        if not data.lstrip().startswith(b"<?xml") and b"<urlset" not in data[:2000] and b"<sitemapindex" not in data[:2000]:
            raise RuntimeError("ilan.gov.tr site haritası geçerli XML değil")
        return data


def _sitemap_locations(url: str, depth: int = 0) -> list[str]:
    import xml.etree.ElementTree as ET
    root = ET.fromstring(_get_sitemap_xml(url))
    tag = root.tag.rsplit("}", 1)[-1].lower()
    locations = []
    if tag == "sitemapindex" and depth < 2:
        for node in root:
            if node.tag.rsplit("}", 1)[-1].lower() != "sitemap":
                continue
            loc = next((child.text for child in node if child.tag.rsplit("}", 1)[-1].lower() == "loc"), None)
            if loc and urlparse(loc).hostname == "www.ilan.gov.tr":
                try:
                    locations.extend(_sitemap_locations(loc, depth + 1))
                except Exception:
                    continue
    elif tag == "urlset":
        for node in root:
            if node.tag.rsplit("}", 1)[-1].lower() != "url":
                continue
            loc = next((child.text for child in node if child.tag.rsplit("}", 1)[-1].lower() == "loc"), None)
            if loc and _is_detail_url(loc):
                locations.append(loc)
    return locations


def _sitemap_personnel_candidates() -> list[dict]:
    sitemap_urls = (
        "https://www.ilan.gov.tr/sitemap/daily-ads.xml",
        "https://www.ilan.gov.tr/sitemap/ads.xml",
    )
    locations = []
    errors = []
    for sitemap_url in sitemap_urls:
        try:
            locations.extend(_sitemap_locations(sitemap_url))
        except Exception as exc:
            errors.append(f"{sitemap_url}: {type(exc).__name__}: {exc}")
    # Keep the daily entries first and cap work on the full archive.
    unique = list(dict.fromkeys(locations))[:2500]
    found = []
    for url in unique:
        try:
            html = _get(url, timeout=15, limit=1_500_000)
        except Exception:
            continue
        normalized = re.sub(r"\s+", " ", html).casefold()
        if not any(marker in normalized for marker in (
            "personel alımı", "kamu-akademik personel", "kamu personel alımı",
            "askeri personel", "sivil memur alımı",
        )):
            continue
        found.append(_detail_candidate(url, ""))
        if len(found) >= MAX_TOTAL:
            break
    if not found and errors:
        raise RuntimeError("Resmî site haritası okunamadı: " + " | ".join(errors)[:900])
    return found


def _category_html_candidates(page: int) -> list[dict]:
    """Fallback to links exposed in the official public category HTML."""
    html = _get(page_url(page), timeout=25, limit=5_000_000)
    parser = _Links()
    parser.feed(html)
    links = []
    seen = set()
    for href, label in parser.links:
        if not href:
            continue
        url = urljoin(page_url(page), href)
        if _is_detail_url(url) and url not in seen:
            seen.add(url)
            links.append((url, label))
    # Some versions serialize listing URLs in script data rather than anchors.
    for match in re.finditer(r"""(?:urlStr|url|href)["']?\s*[:=]\s*["']([^"']*/ilan/kurum-ilanlari\?[^"']+)""", html, re.IGNORECASE):
        url = urljoin("https://www.ilan.gov.tr", match.group(1).replace("\\/", "/"))
        if _is_detail_url(url) and url not in seen:
            seen.add(url)
            links.append((url, ""))
    return [_detail_candidate(url, label) for url, label in links]


def fetch_ilan_gov_announcements() -> list[dict]:
    """Read the official personnel category; fall back to public HTML and sitemaps."""
    found = []
    seen = set()
    pages_checked = 0
    total_count = None
    page = 1
    while len(found) < MAX_TOTAL:
        try:
            result = _api_post(page)
        except Exception as exc:
            api_error = str(exc)
            html_error = None
            try:
                html_rows = _category_html_candidates(page)
            except Exception as html_exc:
                html_rows = []
                html_error = str(html_exc)
            for row in html_rows:
                if row["source_url"] not in seen:
                    seen.add(row["source_url"])
                    found.append(row)
            if not found:
                try:
                    for row in _sitemap_personnel_candidates():
                        if row["source_url"] not in seen:
                            seen.add(row["source_url"])
                            found.append(row)
                except Exception as sitemap_exc:
                    status_match = re.search(r"\bHTTP\s+(\d{3})\b", api_error)
                    _LAST_STATUS["ILAN_GOV"] = {
                        "last_checked_at": checked_at(),
                        "last_result": "error",
                        "candidates_found": 0,
                        "total_count": None,
                        "error": (
                            api_error + " | Kategori HTML yedeği: "
                            + (html_error or "ilan bağlantısı bulunamadı")
                            + " | Site haritası yedeği: " + str(sitemap_exc)
                        )[:1200],
                        "http_status": int(status_match.group(1)) if status_match else None,
                        "pages_checked": pages_checked,
                        "sort": "publish_time_desc",
                    }
                    raise RuntimeError(_LAST_STATUS["ILAN_GOV"]["error"]) from exc
            pages_checked += 1
            _LAST_STATUS["ILAN_GOV"] = {
                "last_checked_at": checked_at(),
                "last_result": "partial" if found else "error",
                "candidates_found": len(found),
                "total_count": None,
                "error": (
                    f"API erişimi engellendi ({api_error}); alternatif resmî kaynaklardan "
                    f"{len(found)} ilan bulundu. Toplam ilan sayısı doğrulanamadı."
                    if found else
                    f"API erişimi engellendi ({api_error}); kategori HTML ve site haritası yedeklerinde ilan bulunamadı."
                ),
                "http_status": 403 if "HTTP 403" in api_error else None,
                "pages_checked": pages_checked,
                "sort": "publish_time_desc",
            }
            if found:
                return found
            raise RuntimeError(_LAST_STATUS["ILAN_GOV"]["error"]) from exc

        pages_checked += 1
        ads = result["ads"]
        if total_count is None:
            try:
                total_count = int(result.get("totalCount", len(ads)))
            except (TypeError, ValueError):
                total_count = len(ads)
        for item in ads:
            if not isinstance(item, dict):
                continue
            candidate = _api_item_candidate(item)
            if candidate and candidate["source_url"] not in seen:
                seen.add(candidate["source_url"])
                found.append(candidate)
        if not ads or len(ads) < PAGE_SIZE or len(found) >= min(total_count, MAX_TOTAL):
            break
        page += 1

    complete = bool(found) and len(found) >= min(total_count or len(found), MAX_TOTAL)
    _LAST_STATUS["ILAN_GOV"] = {
        "last_checked_at": checked_at(),
        "last_result": "success" if complete else "partial",
        "candidates_found": len(found),
        "total_count": total_count,
        "error": None if complete else (
            f"Kaynak toplamı {total_count or 0}; alınan kayıt {len(found)}. "
            "Toplamın tamamı doğrulanamadı."
            if found else "ilan.gov.tr API yanıt verdi ancak Personel Alımı filtresinde ilan döndürmedi."
        ),
        "pages_checked": pages_checked,
        "sort": "publish_time_desc",
    }
    return found


def source_status() -> list[dict]:
    item = SOURCES["ILAN_GOV"]
    last = _LAST_STATUS.get("ILAN_GOV", {})
    return [{
        "key": "ILAN_GOV",
        "name": item["name"],
        "url": item["url"],
        "mode": "Yalnızca Personel Alımı kategorisi; yayın tarihi azalan sırada (en yeni önce)",
        "last_checked_at": last.get("last_checked_at"),
        "last_result": last.get("last_result", "not_checked"),
        "candidates_found": last.get("candidates_found", 0),
        "total_count": last.get("total_count"),
        "error": last.get("error"),
        "pages_checked": last.get("pages_checked", 0),
        "http_status": last.get("http_status"),
        "sort": last.get("sort", "publish_time_desc"),
    }]


def checked_at() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


# Backward-compatible import name used by existing scheduler/tests.
def fetch_all_announcements() -> list[dict]:
    return fetch_ilan_gov_announcements()
