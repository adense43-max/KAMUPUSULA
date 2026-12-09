"""Permission-based, rate-limited importer for Kamu İlan Takip."""
from __future__ import annotations
import re
import time
from collections import deque
from datetime import datetime, timezone
from urllib.parse import urljoin, urlparse, parse_qs, urldefrag
import requests
from bs4 import BeautifulSoup

BASE = "https://kamuilantakip.com"
INDEX = BASE + "/ilanlar"
SOURCE_NAME = "Kamu İlan Takip"
HEADERS = {
    "User-Agent": "KamuPusula/1.0 (+https://kamupusula.onrender.com; authorized public listing index)",
    "Accept": "text/html,application/xhtml+xml,application/pdf;q=0.9,*/*;q=0.8",
}

def _absolute(url: str, base: str) -> str:
    return urldefrag(urljoin(base, url))[0]

def _is_detail(url: str) -> bool:
    p = urlparse(url)
    return p.netloc.endswith("kamuilantakip.com") and bool(re.match(r"^/ilan/[^/]+", p.path))

def _is_listing_page(url: str) -> bool:
    p = urlparse(url)
    return p.netloc.endswith("kamuilantakip.com") and p.path.rstrip("/") == "/ilanlar"

def _date(text: str, label: str) -> str | None:
    m = re.search(label + r"\\s*[:：]?\\s*(\\d{1,2})[./-](\\d{1,2})[./-](\\d{4})", text, re.I)
    if not m:
        m = re.search(label + r"\\s*[:：]?\\s*(\\d{1,2})\\s+(Ocak|Şubat|Mart|Nisan|Mayıs|Haziran|Temmuz|Ağustos|Eylül|Ekim|Kasım|Aralık)\\s+(\\d{4})", text, re.I)
        if m:
            months = {"ocak":"01","şubat":"02","mart":"03","nisan":"04","mayıs":"05","haziran":"06","temmuz":"07","ağustos":"08","eylül":"09","ekim":"10","kasım":"11","aralık":"12"}
            try: return f"{m.group(3)}-{months[m.group(2).casefold()]}-{int(m.group(1)):02d}"
            except Exception: return None
    if m:
        try: return f"{m.group(3)}-{int(m.group(2)):02d}-{int(m.group(1)):02d}"
        except Exception: return None
    return None

def scan(progress=None):
    session = requests.Session()
    session.headers.update(HEADERS)
    pages, details, errors = set(), {}, []
    queue = deque([INDEX])
    checked_pages = 0
    while queue:
        page_url = queue.popleft()
        if page_url in pages: continue
        pages.add(page_url)
        try:
            response = session.get(page_url, timeout=(12, 35))
            response.raise_for_status()
            if "text/html" not in response.headers.get("content-type", "").lower():
                raise ValueError("Liste sayfası HTML döndürmedi")
            soup = BeautifulSoup(response.text, "html.parser")
            checked_pages += 1
            for a in soup.select('a[href]'):
                href = _absolute(a.get("href", ""), page_url)
                if _is_detail(href):
                    details.setdefault(href, a.get_text(" ", strip=True))
                elif _is_listing_page(href):
                    q = parse_qs(urlparse(href).query)
                    if any(k in q for k in ("sayfa", "page", "p")) and href not in pages:
                        queue.append(href)
            # Explicit next-page links may use a different query parameter.
            for a in soup.select('a[rel~="next"], a[aria-label*="sonraki" i], a[title*="sonraki" i]'):
                href = _absolute(a.get("href", ""), page_url)
                if _is_listing_page(href) and href not in pages: queue.append(href)
            if progress: progress({"stage":"listing","progress":min(45, 3+checked_pages),"completed":checked_pages,"total":len(pages)+len(queue),"found":len(details)})
        except Exception as exc:
            errors.append({"url":page_url,"error":f"{type(exc).__name__}: {str(exc)[:220]}"})
        time.sleep(0.35)

    candidates, detail_errors = [], []
    for index, (url, anchor_title) in enumerate(details.items(), 1):
        try:
            response = session.get(url, timeout=(12, 40))
            response.raise_for_status()
            soup = BeautifulSoup(response.text, "html.parser")
            for node in soup(["script","style","noscript","svg","nav","footer"]): node.decompose()
            title_node = soup.find("h1") or soup.find("title")
            title = title_node.get_text(" ", strip=True) if title_node else anchor_title
            title = re.sub(r"\\s*\\|\\s*Kamu İlan Takip.*$", "", title, flags=re.I).strip()
            full_text = soup.get_text("\\n", strip=True)
            # Find the institution value from the explicit metadata label where available.
            institution = ""
            lines = [re.sub(r"\\s+"," ",x).strip() for x in full_text.splitlines() if x.strip()]
            for i, line in enumerate(lines):
                if re.search(r"^(ilan sahibi|kurum|işveren|ilanı veren kurum)\\s*:?$", line, re.I) and i+1 < len(lines):
                    institution = lines[i+1]; break
                m = re.match(r"^(ilan sahibi|kurum|işveren|ilanı veren kurum)\\s*:\\s*(.+)$", line, re.I)
                if m: institution = m.group(2); break
            if not institution:
                institution = next((x for x in lines if x and x.casefold() not in (title.casefold(), "ilan metninin tamamı")), "Kurum bilgisi kaynak sayfasında belirtilmemiş")
            pdf_url = None
            for a in soup.select('a[href]'):
                href = _absolute(a.get("href",""), url)
                label = (a.get_text(" ",strip=True)+" "+href).casefold()
                if ".pdf" in urlparse(href).path.casefold() or "pdf" in label:
                    pdf_url = href
                    break
            city = None
            for line in lines:
                m = re.match(r"^(şehir|il)\\s*:\\s*(.+)$", line, re.I)
                if m: city=m.group(2); break
            start = _date(full_text, r"(?:başvuru başlangıç tarihi|duyuru başlangıç tarihi|başvuruların başlangıç tarihi)")
            end = _date(full_text, r"(?:son başvuru tarihi|başvuru bitiş tarihi|son başvuru)")
            candidates.append({
                "title": title[:240] or anchor_title or "Başlıksız kamu ilanı",
                "institution": institution[:180],
                "description": full_text[:30000],
                "source_url": url,
                "source_reference_url": url,
                "source_name": SOURCE_NAME,
                "last_checked_at": datetime.now(timezone.utc).isoformat(),
                "pdf_url": pdf_url,
                "city": city,
                "announcement_start_date": None,
                "application_start_date": start,
                "application_end_date": end,
                "deadline": end,
                "recruitment_type": None,
                "vacancy_count": None,
                "application_method": None,
                "positions": [],
                "eligibility_rules": {},
            })
        except Exception as exc:
            detail_errors.append({"url":url,"title":anchor_title,"error":f"{type(exc).__name__}: {str(exc)[:220]}"})
        if progress:
            progress({"stage":"details","progress":45+int(38*index/max(1,len(details))),"completed":index,"total":len(details),"found":len(details)})
        time.sleep(0.35)
    return candidates, {"pages_checked":checked_pages,"detail_links_found":len(details),
                        "details_read":len(candidates),"listing_page_errors":errors,
                        "detail_errors":detail_errors,"errors":len(errors)+len(detail_errors)}
