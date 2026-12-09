"""Public ilan.gov.tr personnel-advertisement collector.

Uses the site's publicly exposed AdsByFilter endpoint with the exact ats=5
(Personel) filter. Requests are bounded, TLS verification stays enabled, and
upstream errors are surfaced instead of being reported as zero results.
"""
import html
import json
import re
import time
from datetime import datetime, timezone
from html.parser import HTMLParser
from urllib.parse import urljoin, urlparse
from urllib.request import Request, urlopen

BASE_URL = "https://www.ilan.gov.tr"
LIST_URL = BASE_URL + "/ilan/tum-ilanlar/personel-alimi?ats=5"
SEARCH_URL = BASE_URL + "/api/api/services/app/Ad/AdsByFilter"
DETAIL_URL = BASE_URL + "/api/api/services/app/AdDetail/GetAdDetail"
SOURCE_NAME = "ilan.gov.tr – Personel Alımı"
PAGE_SIZE = 50
MAX_PAGES = 20
_TIMEOUT = 25
_LAST_STATUS = {}

_HEADERS = {
    "Accept": "application/json, text/plain, */*",
    "Accept-Language": "tr-TR,tr;q=0.9,en-US;q=0.7,en;q=0.5",
    "Cache-Control": "no-cache",
    "Content-Type": "application/json-patch+json",
    "Origin": BASE_URL,
    "Pragma": "no-cache",
    "Referer": LIST_URL,
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
    "X-Requested-With": "XMLHttpRequest",
    "X-Request-Origin": "IGT-UI",
}


class _Text(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts = []
        self.skip = 0

    def handle_starttag(self, tag, attrs):
        if tag in {"script", "style", "noscript", "svg", "iframe"}:
            self.skip += 1

    def handle_endtag(self, tag):
        if tag in {"script", "style", "noscript", "svg", "iframe"} and self.skip:
            self.skip -= 1

    def handle_data(self, data):
        if not self.skip and data.strip():
            self.parts.append(data.strip())


class _Links(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.links = []
        self.href = None
        self.parts = []

    def handle_starttag(self, tag, attrs):
        if tag == "a":
            self._save()
            self.href = dict(attrs).get("href")
            self.parts = []

    def handle_data(self, data):
        if self.href:
            self.parts.append(data)

    def handle_endtag(self, tag):
        if tag == "a":
            self._save()

    def _save(self):
        if self.href:
            self.links.append((self.href, " ".join(" ".join(self.parts).split())))
        self.href = None
        self.parts = []


def checked_at():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _request(url, method="GET", body=None):
    parsed = urlparse(url)
    if parsed.scheme != "https" or parsed.hostname not in {"www.ilan.gov.tr", "ilan.gov.tr", "medya.ilan.gov.tr"}:
        raise ValueError("Yalnızca ilan.gov.tr HTTPS adresleri okunabilir")
    data = json.dumps(body, ensure_ascii=False).encode("utf-8") if body is not None else None
    headers = dict(_HEADERS)
    if data is not None:
        headers["Content-Length"] = str(len(data))
    req = Request(url, data=data, headers=headers, method=method)
    try:
        with urlopen(req, timeout=_TIMEOUT) as response:
            if response.status != 200:
                raise RuntimeError(f"ilan.gov.tr HTTP {response.status}")
            raw = response.read(8_000_001)
            if len(raw) > 8_000_000:
                raise RuntimeError("ilan.gov.tr yanıtı izin verilen boyutu aşıyor")
            return raw
    except Exception as exc:
        code = getattr(exc, "code", None)
        if code:
            raise RuntimeError(f"ilan.gov.tr HTTP {code}") from exc
        raise


def _api_json(url, method="GET", body=None):
    raw = _request(url, method, body)
    try:
        value = json.loads(raw.decode("utf-8-sig"))
    except Exception as exc:
        raise RuntimeError("ilan.gov.tr API geçerli JSON döndürmedi") from exc
    if isinstance(value, dict) and value.get("success") is False:
        raise RuntimeError("ilan.gov.tr API isteği başarısız: " + str(value.get("error", "bilinmeyen hata"))[:250])
    return value


def _plain(value):
    parser = _Text()
    parser.feed(str(value or ""))
    return re.sub(r"\s+", " ", " ".join(parser.parts)).strip()


def _date(value):
    text = str(value or "").strip()
    for pattern, fmt in (
        (r"^(\d{1,2})[./-](\d{1,2})[./-](20\d{2})$", "%d.%m.%Y"),
        (r"^(20\d{2})-(\d{1,2})-(\d{1,2})", "%Y-%m-%d"),
    ):
        match = re.search(pattern, text)
        if match:
            try:
                if fmt == "%d.%m.%Y":
                    return datetime.strptime(".".join(match.groups()), fmt).date().isoformat()
                return datetime.strptime("-".join(match.groups()), fmt).date().isoformat()
            except ValueError:
                return None
    months = {"ocak":1,"şubat":2,"mart":3,"nisan":4,"mayıs":5,"haziran":6,
              "temmuz":7,"ağustos":8,"eylül":9,"ekim":10,"kasım":11,"aralık":12}
    match = re.search(r"(\d{1,2})\s+([a-zçğıöşü]+)\s+(20\d{2})", text, re.I)
    if match and match.group(2).casefold() in months:
        try:
            return datetime(int(match.group(3)), months[match.group(2).casefold()], int(match.group(1))).date().isoformat()
        except ValueError:
            return None
    return None


def _filter_value(filters, *needles):
    for item in filters or []:
        key = str(item.get("key") or "").casefold()
        if any(needle in key for needle in needles):
            return item.get("value")
    return None


def _detail(ad):
    ad_id = ad.get("id")
    url_path = str(ad.get("urlStr") or "")
    page_url = urljoin(BASE_URL, url_path) if url_path else LIST_URL
    detail = {}
    if ad_id is not None:
        response = _api_json(DETAIL_URL + "?id=" + str(ad_id))
        detail = response.get("result") or {}
        if not isinstance(detail, dict):
            detail = {}

    title = str(detail.get("title") or ad.get("title") or "").strip()
    institution = str(detail.get("advertiserName") or ad.get("advertiserName") or "Kurum bilgisi kaynakta belirtilmemiş").strip()
    filters = detail.get("adTypeFilters") or ad.get("adTypeFilters") or []
    content_html = detail.get("content") or ""
    description = _plain(content_html)
    links = _Links()
    links.feed(content_html)
    pdf_url = None
    application_url = None
    for href, label in links.links:
        target = urljoin(page_url, href)
        parsed = urlparse(target)
        if parsed.scheme != "https":
            continue
        if parsed.path.casefold().endswith(".pdf") and parsed.hostname in {"www.ilan.gov.tr", "ilan.gov.tr", "medya.ilan.gov.tr"}:
            pdf_url = target
        elif any(word in (label or "").casefold() for word in ("başvuru", "müracaat", "başvur")):
            application_url = target

    end_value = _filter_value(filters, "son başvuru", "başvuru bitiş", "müracaat bitiş", "son müracaat")
    start_value = _filter_value(filters, "başvuru başlangıç", "başvuru tarihi başlangıç", "müracaat başlangıç")
    deadline = _date(end_value)
    application_start = _date(start_value)
    publish_date = detail.get("publishStartDate") or ad.get("publishStartDate")

    if not description:
        description = "İlan.gov.tr personel alımı listesinde bulundu. Ayrıntılı ilan metni bu taramada alınamadı."
    return {
        "title": title[:240],
        "institution": institution[:240],
        "description": description[:40000],
        "source_url": page_url,
        "source_reference_url": page_url,
        "source_name": "ilan.gov.tr",
        "official_url": page_url,
        "pdf_url": pdf_url,
        "eligibility_rules": {},
        "city": detail.get("addressCityName") or ad.get("addressCityName"),
        "deadline": deadline,
        "announcement_start_date": _date(publish_date),
        "application_start_date": application_start,
        "application_end_date": deadline,
        "positions": [],
        "recruitment_type": "Personel alımı",
        "vacancy_count": None,
        "application_method": application_url,
        "last_checked_at": checked_at(),
        "source_ad_id": str(ad_id) if ad_id is not None else None,
        "source_ad_no": ad.get("adNo") or detail.get("adNo"),
        "source_filters": filters,
    }


def fetch_ilan_gov_announcements(progress_callback=None):
    """Fetch all available personnel ads using ats=5; fail loudly on upstream errors."""
    started = checked_at()
    candidates = []
    seen = set()
    pages_checked = 0
    total_count = None

    def report(stage, progress, completed=0, total=0):
        if progress_callback:
            try:
                progress_callback({"stage": stage, "progress": int(progress),
                                   "completed": int(completed), "total": int(total),
                                   "found": len(candidates)})
            except Exception:
                pass

    try:
        for page in range(1, MAX_PAGES + 1):
            body = {
                "keys": {"ats": [5], "currentPage": [page]},
                "sorting": "publish_time desc",
                "skipCount": (page - 1) * PAGE_SIZE,
                "maxResultCount": PAGE_SIZE,
            }
            response = _api_json(SEARCH_URL, "POST", body)
            result = response.get("result") or {}
            if not isinstance(result, dict):
                raise RuntimeError("ilan.gov.tr API yanıtında result alanı bulunamadı")
            ads = result.get("ads")
            if not isinstance(ads, list):
                raise RuntimeError("ilan.gov.tr API yanıtında result.ads listesi bulunamadı")
            pages_checked += 1
            if total_count is None:
                total_count = int(result.get("numFound") or 0)
            if not ads:
                break
            new_ads = 0
            for ad in ads:
                ad_id = str(ad.get("id") or ad.get("adNo") or ad.get("urlStr") or "")
                if not ad_id or ad_id in seen:
                    continue
                seen.add(ad_id)
                new_ads += 1
                try:
                    candidates.append(_detail(ad))
                except Exception as exc:
                    # Preserve the real list record; detail failure is visible in the description.
                    path = str(ad.get("urlStr") or "")
                    page_url = urljoin(BASE_URL, path) if path else LIST_URL
                    candidates.append({
                        "title": str(ad.get("title") or "Personel alım ilanı")[:240],
                        "institution": str(ad.get("advertiserName") or "Kurum bilgisi kaynakta belirtilmemiş")[:240],
                        "description": "İlan listesinde bulundu; ayrıntı servisi okunamadı: " + type(exc).__name__,
                        "source_url": page_url, "source_reference_url": page_url,
                        "source_name": "ilan.gov.tr", "official_url": page_url,
                        "pdf_url": None, "eligibility_rules": {},
                        "city": ad.get("addressCityName"), "deadline": None,
                        "announcement_start_date": _date(ad.get("publishStartDate")),
                        "application_start_date": None, "application_end_date": None,
                        "positions": [], "recruitment_type": "Personel alımı",
                        "vacancy_count": None, "application_method": None,
                        "last_checked_at": checked_at(), "source_ad_id": str(ad_id),
                        "source_ad_no": ad.get("adNo"),
                    })
            report("listing_and_details", min(95, 5 + 90 * min(len(candidates), max(total_count or len(candidates), 1)) / max(total_count or len(candidates), 1)),
                   len(candidates), total_count or len(candidates))
            if len(ads) < PAGE_SIZE or not new_ads or (total_count and len(candidates) >= total_count):
                break
            time.sleep(0.25)

        if pages_checked == 0:
            raise RuntimeError("ilan.gov.tr API'den sayfa alınamadı")
        if not candidates and total_count:
            raise RuntimeError(f"API toplam {total_count} ilan bildirdi ancak kayıtlar ayrıştırılamadı")
        status = "success" if (total_count is None or len(candidates) >= total_count or len(candidates) < PAGE_SIZE) else "partial"
        _LAST_STATUS["ILAN_GOV_TR"] = {
            "last_checked_at": checked_at(), "last_result": status,
            "candidates_found": len(candidates), "total_count": total_count,
            "pages_checked": pages_checked, "pages_expected": ((total_count + PAGE_SIZE - 1) // PAGE_SIZE) if total_count else None,
            "error": None if status == "success" else "Sayfalama sınırına ulaşıldı; tüm ilanlar alınamamış olabilir.",
            "duration_started_at": started,
        }
        report("ready", 100, len(candidates), total_count or len(candidates))
        return candidates
    except Exception as exc:
        _LAST_STATUS["ILAN_GOV_TR"] = {
            "last_checked_at": checked_at(), "last_result": "error",
            "candidates_found": len(candidates), "total_count": total_count,
            "pages_checked": pages_checked,
            "error": f"{type(exc).__name__}: {str(exc)[:500]}",
        }
        raise


def source_status():
    last = _LAST_STATUS.get("ILAN_GOV_TR", {})
    return [{
        "key": "ILAN_GOV_TR", "name": SOURCE_NAME, "url": LIST_URL,
        "mode": "AdsByFilter API, ats=5 (Personel), detay servisi ve resmî PDF bağlantıları",
        "last_checked_at": last.get("last_checked_at"),
        "last_result": last.get("last_result", "not_checked"),
        "candidates_found": last.get("candidates_found", 0),
        "total_count": last.get("total_count"),
        "pages_checked": last.get("pages_checked", 0),
        "pages_expected": last.get("pages_expected"),
        "error": last.get("error"),
    }]
