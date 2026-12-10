"""Public MemuRobotu listings collector for KamuPusula.

Reads only publicly accessible listing pages and follows the source links exposed
on those pages. It never logs in, bypasses access controls, or fabricates facts.
"""
from __future__ import annotations

import re
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from html.parser import HTMLParser
from urllib.parse import urljoin, urlparse, parse_qs
import requests

SOURCE_NAME = "MemuRobotu"
BASE_URL = "https://memurobotu.com"
LIST_URL = BASE_URL + "/ilanlar/tumu"
MAX_PAGES = 20
MAX_LISTINGS = 1200
MAX_DETAIL_WORKERS = 6
_HEADERS = {
    "User-Agent": "Mozilla/5.0 (compatible; KamuPusula/1.0; +https://kamupusula.onrender.com)",
    "Accept": "text/html,application/xhtml+xml,application/pdf;q=0.9,*/*;q=0.8",
    "Accept-Language": "tr-TR,tr;q=0.9,en;q=0.7",
}
_LAST_STATUS = {"status": "idle", "pages_checked": 0, "expected_total": None,
                "found": 0, "detail_errors": [], "checked_at": None}


class MemuRobotuError(RuntimeError):
    pass


class _PageParser(HTMLParser):
    BLOCKS = {"p", "div", "section", "article", "li", "tr", "td", "th", "h1", "h2",
              "h3", "h4", "br", "summary", "dt", "dd"}
    SKIP = {"script", "style", "noscript", "svg"}
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts = []
        self.links = []
        self.rows = []
        self._row = None
        self._cell = None
        self._skip = 0
        self._heading = None
    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag in self.SKIP:
            self._skip += 1
            return
        if self._skip:
            return
        if tag == "a" and attrs.get("href"):
            self.links.append((attrs["href"], attrs.get("aria-label") or attrs.get("title") or ""))
        if tag == "tr":
            self._row = []
        elif tag in ("td", "th") and self._row is not None:
            self._cell = []
        if tag in self.BLOCKS:
            self.parts.append("\n")
    def handle_endtag(self, tag):
        if tag in self.SKIP:
            self._skip = max(0, self._skip - 1)
            return
        if self._skip:
            return
        if tag in ("td", "th") and self._row is not None and self._cell is not None:
            value = " ".join("".join(self._cell).split())
            self._row.append(value)
            self._cell = None
        elif tag == "tr" and self._row is not None:
            if any(self._row):
                self.rows.append(self._row)
            self._row = None
        if tag in self.BLOCKS:
            self.parts.append("\n")
    def handle_data(self, data):
        if self._skip:
            return
        value = data.strip()
        if not value:
            return
        self.parts.append(value + " ")
        if self._cell is not None:
            self._cell.append(value)
    @property
    def text(self):
        return re.sub(r"[ \t]+", " ", "".join(self.parts)).replace("\r", "").strip()


def _get(url, timeout=25):
    parsed = urlparse(url)
    if parsed.scheme != "https" or parsed.hostname not in {"memurobotu.com", "www.memurobotu.com", "api.memurobotu.com"}:
        raise MemuRobotuError("Kaynak alan adı doğrulanamadı")
    response = requests.get(url, headers=_HEADERS, timeout=(8, timeout))
    response.raise_for_status()
    if len(response.content) > 12_000_000:
        raise MemuRobotuError("Kaynak sayfası boyut sınırını aştı")
    return response


def _parse_html(html):
    parser = _PageParser()
    parser.feed(html or "")
    return parser


def _normal_date(value):
    value = str(value or "").strip()
    match = re.search(r"\b(\d{1,2})[./-](\d{1,2})[./-](20\d{2})\b", value)
    if match:
        d, m, y = map(int, match.groups())
        try:
            return datetime(y, m, d).date().isoformat()
        except ValueError:
            return None
    months = {"ocak":1,"şubat":2,"mart":3,"nisan":4,"mayıs":5,"haziran":6,
              "temmuz":7,"ağustos":8,"eylül":9,"ekim":10,"kasım":11,"aralık":12}
    match = re.search(r"\b(\d{1,2})\s+([a-zçğıöşü]+)\s+(20\d{2})\b", value, re.I)
    if match and match.group(2).casefold() in months:
        try:
            return datetime(int(match.group(3)), months[match.group(2).casefold()], int(match.group(1))).date().isoformat()
        except ValueError:
            return None
    return None


def _labeled_value(text, label, pattern):
    match = re.search(label + r"\s*[:：-]?\s*" + pattern, text, re.I)
    return match.group(1).strip() if match else None


def _listing_urls(page):
    parser = _parse_html(page)
    found = []
    for href, _label in parser.links:
        absolute = urljoin(BASE_URL, href)
        parsed = urlparse(absolute)
        if parsed.scheme == "https" and parsed.hostname in {"memurobotu.com", "www.memurobotu.com"} and re.match(r"^/ilan/[^/?#]+", parsed.path):
            if absolute not in found:
                found.append(absolute.split("#")[0])
    return found, parser


def _page_candidates(first_html):
    queue = [LIST_URL]
    seen_pages = set()
    listing_urls = []
    expected_total = None
    first = first_html
    while queue and len(seen_pages) < MAX_PAGES:
        url = queue.pop(0)
        if url in seen_pages:
            continue
        seen_pages.add(url)
        try:
            html = first if url == LIST_URL and first is not None else _get(url).text
        except Exception:
            continue
        urls, parser = _listing_urls(html)
        for item_url in urls:
            if item_url not in listing_urls:
                listing_urls.append(item_url)
        total_match = re.search(r"(\d{1,4})\s+açık ilan", parser.text, re.I)
        if total_match:
            expected_total = max(expected_total or 0, int(total_match.group(1)))
        # Follow only pagination links to the same public listing route.
        for href, _label in parser.links:
            absolute = urljoin(BASE_URL, href)
            p = urlparse(absolute)
            if p.scheme != "https" or p.hostname not in {"memurobotu.com", "www.memurobotu.com"}:
                continue
            if p.path.rstrip("/") != "/ilanlar/tumu" or not p.query:
                continue
            query = parse_qs(p.query)
            if any(k.casefold() in {"page", "sayfa", "p", "cursor"} for k in query):
                if absolute not in seen_pages and absolute not in queue:
                    queue.append(absolute)
        if expected_total and len(listing_urls) >= expected_total:
            break
    return listing_urls[:MAX_LISTINGS], len(seen_pages), expected_total


def _detail_to_candidate(url):
    response = _get(url, timeout=30)
    parser = _parse_html(response.text)
    text = parser.text
    if len(text) < 250 or "ilan" not in text.casefold():
        raise MemuRobotuError("İlan detay sayfası okunamadı")
    title_match = re.search(r"(?:^|\n)\s*([^\n]{4,220})\s*\n\s*(?:Memur|Sözleşmeli personel|İşçi|Akademik personel|Askeri personel)", text, re.I)
    title = title_match.group(1).strip(" –-") if title_match else None
    h1_match = re.search(r"(?:^|\n)\s*([^\n]{4,220})\s*\n", text)
    # The page's first h1 is retained in the raw text; fall back to a concise
    # title-like phrase before the status label.
    if not title:
        title = h1_match.group(1).strip() if h1_match else None
    if not title:
        title = url.rstrip("/").split("/")[-1].rsplit("-", 1)[0].replace("-", " ").title()
    institution = None
    for href, label in parser.links:
        if "/kurum/" in href and label.strip():
            institution = label.strip()
            break
    if not institution:
        crumb = re.search(r"/\s*([^\n]{3,180})\s*[–-]\s*" + re.escape(title[:40]), text, re.I)
        if crumb:
            institution = crumb.group(1).strip()
    institution = institution or "Kurum bilgisi kaynak detayında doğrulanamadı"

    deadline = _normal_date(_labeled_value(text, r"Son başvuru", r"([^\n]{4,40})"))
    start = _normal_date(_labeled_value(text, r"Başvuru başlangıcı", r"([^\n]{4,40})"))
    count_match = re.search(r"Kontenjan\s+(\d[\d.]*)\s+kişi", text, re.I)
    vacancy = int(count_match.group(1).replace(".", "")) if count_match else None
    city_match = re.search(r"(?:Yer|Görev yeri)\s+(?:İlan geneli\s+)?([^\n]{2,100})", text, re.I)
    city = city_match.group(1).strip() if city_match else None
    if city and ("—" in city or city.casefold() in {"ilan geneli", "belirtilmemiş"}):
        city = None
    score_types = sorted(set(x.upper() for x in re.findall(r"\bKPSS\s*(P\d{1,3})\b", text, re.I)))
    score_matches = re.findall(r"KPSS\\s*P\\d{1,3}[^\\n]{0,80}?(?:en az|asgari)\\s*(\\d{2,3})\\b|KPSS Taban Puanı\\s*\\n\\s*En az\\s*(\\d{2,3})", text, re.I)
    score_values = sorted({int(first or second) for first, second in score_matches if first or second})
    rules = {}
    if score_types:
        rules["kpss_score_types"] = score_types
    # A single global minimum is safe only when the page exposes one distinct
    # threshold. Multi-position differences remain in the raw position text.
    if len(score_values) == 1:
        rules["kpss_min_score"] = score_values[0]
    if len(score_types) == 1:
        rules["kpss_score_type"] = score_types[0]
    edu = []
    for label, pat in (("Ortaöğretim", r"ortaöğretim|lise"), ("Ön lisans", r"ön\s*lisans"), ("Lisans", r"lisans")):
        if re.search(pat, text, re.I):
            edu.append(label)
    if len(edu) == 1:
        rules["education_levels"] = edu

    positions = []
    for row in parser.rows:
        if len(row) >= 4 and re.search(r"\b(?:KPSS|lisans|ön lisans|ortaöğretim|kontenjan)\b", " ".join(row), re.I):
            positions.append({"title": row[0][:180], "vacancy": row[1][:60],
                              "education": row[3][:180] if len(row) > 3 else None,
                              "score_type": row[4][:100] if len(row) > 4 else None,
                              "score_requirement": row[5][:160] if len(row) > 5 else None})

    official_links = []
    pdf_url = None
    for href, label in parser.links:
        absolute = urljoin(url, href)
        p = urlparse(absolute)
        if p.scheme != "https" or not p.hostname:
            continue
        if p.hostname.endswith("memurobotu.com") and (p.path.endswith("/document/file") or p.path.endswith(".pdf")):
            pdf_url = absolute
        if p.hostname.endswith(("ilan.gov.tr", "gov.tr", "bel.tr", "edu.tr")):
            official_links.append({"url": absolute, "label": label.strip() or "Resmî kurum duyurusu"})
    notice_start = text.casefold().find("ilan metni")
    notice_text = text[notice_start:] if notice_start >= 0 else text
    source_details = {
        "sections": [{"title": "Resmî ilan metni", "content": notice_text[:30000]}],
        "official_links": official_links,
        "application_links": [],
        "source_page": url,
    }
    method = next((x["url"] for x in official_links if re.search(r"başvuru|kariyer|ilan", x["label"], re.I)), None)
    if not method:
        method = next((x["url"] for x in official_links if "ilan.gov.tr" in x["url"]), None)
    published = None
    published_match = re.search(r"(?:Yayın|Yayımlanma|İlan) tarihi\s*[:：-]?\s*([^\n]{4,40})", text, re.I)
    if published_match:
        published = _normal_date(published_match.group(1))
    kind_match = re.search(r"\n\s*(Memur|Sözleşmeli personel|İşçi|Akademik personel|Askeri personel)\s*(?:\n|Yarın|Bugün|\d+ gün)", text, re.I)
    recruitment_type = kind_match.group(1).strip() if kind_match else None
    description = text[:40000]
    if len(description) < 120:
        raise MemuRobotuError("İlan metni yeterli uzunlukta değil")
    return {
        "title": title[:240], "institution": institution[:240], "description": description,
        "source_url": url, "source_reference_url": url, "source_name": SOURCE_NAME,
        "official_url": next((x["url"] for x in official_links if "ilan.gov.tr" in x["url"]), None),
        "official_source_name": "Resmî ilan metni",
        "pdf_url": pdf_url, "summary_source": "official_html",
        "eligibility_rules": rules, "city": city, "deadline": deadline,
        "announcement_start_date": published, "application_start_date": start,
        "application_end_date": deadline, "positions": [x["title"] for x in positions if x.get("title")],
        "recruitment_type": recruitment_type, "vacancy_count": vacancy,
        "application_method": method, "source_details": source_details,
        "last_checked_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }


def fetch_memurobotu_announcements(progress_callback=None):
    """Fetch all visible public listings and enrich each with its public detail page."""
    global _LAST_STATUS
    started = datetime.now(timezone.utc).isoformat(timespec="seconds")
    _LAST_STATUS = {"status": "running", "pages_checked": 0, "expected_total": None,
                    "found": 0, "detail_errors": [], "checked_at": started}
    try:
        first_response = _get(LIST_URL)
        urls, pages_checked, expected = _page_candidates(first_response.text)
        if not urls:
            raise MemuRobotuError("MemuRobotu ilan listesinde ayrıntı bağlantısı bulunamadı")
        _LAST_STATUS.update({"pages_checked": pages_checked, "expected_total": expected, "found": len(urls)})
        if progress_callback:
            progress_callback({"stage": "details", "progress": 8, "completed": 0, "total": len(urls), "found": len(urls)})
        candidates, errors = [], []
        with ThreadPoolExecutor(max_workers=MAX_DETAIL_WORKERS) as pool:
            futures = {pool.submit(_detail_to_candidate, url): url for url in urls}
            done = 0
            for future in as_completed(futures):
                done += 1
                try:
                    candidates.append(future.result())
                except Exception as exc:
                    errors.append({"url": futures[future], "error": f"{type(exc).__name__}: {str(exc)[:220]}"})
                if progress_callback and (done % 5 == 0 or done == len(urls)):
                    progress_callback({"stage": "details", "progress": 8 + int(done * 80 / max(1, len(urls))),
                                       "completed": done, "total": len(urls), "found": len(urls)})
        candidates.sort(key=lambda x: x.get("deadline") or "9999-12-31")
        if not candidates:
            raise MemuRobotuError("İlan listesi bulundu ancak hiçbir detay sayfası doğrulanamadı")
        _LAST_STATUS.update({"status": "completed" if not errors else "partial",
                             "detail_errors": errors[:80], "normalized": len(candidates),
                             "checked_at": datetime.now(timezone.utc).isoformat(timespec="seconds")})
        return candidates
    except Exception as exc:
        _LAST_STATUS.update({"status": "failed", "error": f"{type(exc).__name__}: {str(exc)[:500]}",
                             "checked_at": datetime.now(timezone.utc).isoformat(timespec="seconds")})
        raise


def source_status():
    return dict(_LAST_STATUS)
