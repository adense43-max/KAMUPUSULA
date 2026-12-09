"""Public Kariyer Kapısı collector.

Uses the same public JSON endpoints consumed by the public listing page.
No login, e-Devlet credentials, private candidate data, or access-control bypass.
"""
import html
import json
import os
import re
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from zoneinfo import ZoneInfo
from html.parser import HTMLParser
from urllib.parse import urlparse
import requests

SITE_URL = "https://kariyerkapisi.gov.tr"
API_URL = "https://api.kariyerkapisi.gov.tr/api"
LIST_URL = SITE_URL + "/isealim"
SOURCE_NAME = "Kariyer Kapısı"
MAX_LISTINGS = 1200
MAX_DETAIL_WORKERS = 4
FEED_URL = os.getenv("KARIYER_KAPISI_FEED_URL", "").strip()
_LAST_STATUS = {}

_HEADERS = {
    "Content-Type": "application/json",
    "Origin": SITE_URL,
    "Referer": LIST_URL,
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Accept": "application/json, text/plain, */*",
    "Accept-Language": "tr-TR,tr;q=0.9",
}
_SESSION = requests.Session()
_SESSION.headers.update(_HEADERS)


class KariyerKapisiError(RuntimeError):
    pass


def checked_at():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _post_json(path, payload, timeout=24, retries=2):
    if not path.startswith("/") or ".." in path:
        raise ValueError("Geçersiz Kariyer Kapısı API yolu")
    last_error = None
    for attempt in range(retries):
        try:
            response = _SESSION.post(API_URL + path, json=payload, timeout=(8, timeout))
            if response.status_code == 204:
                return None
            response.raise_for_status()
            if len(response.content) > 8_000_000:
                raise KariyerKapisiError("Kariyer Kapısı API yanıtı boyut sınırını aştı")
            try:
                return response.json()
            except ValueError as exc:
                raise KariyerKapisiError("Kariyer Kapısı API geçerli JSON döndürmedi") from exc
        except requests.RequestException as exc:
            last_error = f"{type(exc).__name__}: {str(exc)[:180]}"
            if getattr(exc.response, "status_code", None) in (400, 401, 403, 404, 405):
                break
        except KariyerKapisiError as exc:
            last_error = str(exc)
            break
        if attempt + 1 < retries:
            time.sleep(1.0 * (2 ** attempt))
    raise KariyerKapisiError(f"{path} isteği başarısız: {last_error or 'bilinmeyen hata'}")

def _unwrap(value):
    if isinstance(value, dict):
        for key in ("data", "result", "response"):
            nested = value.get(key)
            if isinstance(nested, (dict, list)):
                return nested
    return value


def _normal_date(value):
    if not value:
        return None
    raw = str(value).strip()
    try:
        parsed = datetime.fromisoformat(raw.replace("Z", "+00:00"))
        return parsed.date().isoformat()
    except ValueError:
        pass
    match = re.search(r"\b(\d{1,2})[./-](\d{1,2})[./-](20\d{2})\b", raw)
    if match:
        day, month, year = map(int, match.groups())
        try:
            return datetime(year, month, day).date().isoformat()
        except ValueError:
            return None
    return None


def _plain_text(value):
    text = str(value or "")
    text = re.sub(r"\[url=([^\]]+)\](.*?)\[/url\]", r"\2 (\1)", text, flags=re.I | re.S)
    text = re.sub(r"\[url\](.*?)\[/url\]", r"\1", text, flags=re.I | re.S)
    text = re.sub(r"\[/?[a-z*]+(?:=[^\]]{0,100})?\]", " ", text, flags=re.I)
    text = re.sub(r"<\s*br\s*/?>|</\s*(?:p|div|li|h[1-6])\s*>", "\n", text, flags=re.I)
    text = re.sub(r"<[^>]{1,500}>", " ", text)
    text = html.unescape(text)
    text = text.replace("\xa0", " ")
    text = re.sub(r"[ \t\r\f\v]+", " ", text)
    text = re.sub(r"\n\s*\n+", "\n\n", text)
    return text.strip()[:40000]


def _links(raw):
    text = str(raw or "")
    found = []
    for match in re.finditer(r"\[url=([^\]]+)\](.*?)\[/url\]", text, re.I | re.S):
        found.append((html.unescape(match.group(1).strip()), _plain_text(match.group(2))))
    for url in re.findall(r"https?://[^\s<>\]\)\"']+", text, re.I):
        found.append((url.rstrip(".,;"), ""))
    safe = []
    seen = set()
    for url, label in found:
        parsed = urlparse(url)
        if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password:
            continue
        if url not in seen:
            seen.add(url)
            safe.append((url, label))
    return safe


def _extract_rules(text):
    rules = {}
    score_types = sorted(set(x.upper() for x in re.findall(r"\bKPSS\s*(P\d{1,3})\b", text or "", re.I)))
    if score_types:
        rules["kpss_score_types"] = score_types
    minimum = re.search(
        r"(?:en az|asgari|minimum)\s*(\d{2,3})(?:[,.]\d+)?\s*(?:puan)?|KPSS[^.\n]{0,70}?\b(\d{2,3})\s*puan",
        text or "", re.I
    )
    if minimum:
        number = next((x for x in minimum.groups() if x), None)
        if number and 0 <= int(number) <= 100:
            rules["kpss_min_score"] = int(number)
    education = []
    folded = (text or "").casefold()
    for key, patterns in (
        ("lise", (r"ortaöğretim", r"lise mezun")),
        ("ön lisans", (r"ön\s*lisans", r"önlisans")),
        ("lisans", (r"lisans mezun", r"lisans düzey")),
    ):
        if any(re.search(pattern, folded, re.I) for pattern in patterns):
            education.append(key)
    if education:
        rules["education_levels"] = education
    return rules


def _as_list(value):
    value = _unwrap(value)
    if isinstance(value, list):
        return value
    if isinstance(value, dict):
        for key in ("searchIlan", "items", "data", "list", "result"):
            if isinstance(value.get(key), list):
                return value[key]
    return []


def _total_count(response, rows):
    if isinstance(response, dict):
        for key in ("totalCount", "totalRecords", "total", "count", "kayitSayisi"):
            value = response.get(key)
            if isinstance(value, int) and value >= 0:
                return value
    return len(rows) if rows else None

def _active_rows(rows):
    """Mirror Kariyer Kapısı's active-list behavior using Türkiye local dates."""
    now = datetime.now(ZoneInfo("Europe/Istanbul"))
    active = []
    for row in rows:
        raw = row.get("bitTarih") if isinstance(row, dict) else None
        if not raw:
            active.append(row)
            continue
        try:
            end = datetime.fromisoformat(str(raw).replace("Z", "+00:00"))
            if end.tzinfo is None:
                end = end.replace(tzinfo=ZoneInfo("Europe/Istanbul"))
            else:
                end = end.astimezone(ZoneInfo("Europe/Istanbul"))
            end = end.replace(hour=23, minute=59, second=59, microsecond=999999)
            if end >= now:
                active.append(row)
        except ValueError:
            active.append(row)
    return active


def _listing_detail_url(guid):
    return SITE_URL + "/IlanDetay?i=" + str(guid)


def _fetch_detail(guid):
    value = _unwrap(_post_json("/ilan/GetIlanPreviewPublic", {"ilanGuid": guid}))
    if not isinstance(value, dict):
        raise KariyerKapisiError("İlan detay yanıtı beklenen biçimde değil")
    return value


def _fetch_sub_listings(guid):
    value = _unwrap(_post_json("/altilan/GetAltIlanInfoByIlanIdPublic", {"ilanGuid": guid}))
    return _as_list(value)


def _position_info(position):
    quota_rows = position.get("kontenjanList") or []
    quota = []
    total = 0
    cities = []
    for row in quota_rows:
        if not isinstance(row, dict):
            continue
        city = str(row.get("il") or "").strip()
        count = row.get("kontenjan")
        if city and city not in cities:
            cities.append(city)
        if count is not None:
            match = re.search(r"\d+", str(count))
            if match:
                total += int(match.group())
        if city or count is not None:
            quota.append((city, str(count or "").strip()))
    education = str(position.get("ogrenimDurumu") or position.get("egitim") or "").strip()
    return {
        "title": str(position.get("ilanBaslik") or position.get("unvan") or "Pozisyon")[:180],
        "vacancy": total or None,
        "education": education,
        "cities": cities,
        "quota": quota,
        "service_class": str(position.get("hizmetSinifi") or "")[:100],
        "evaluation": [
            {"stage": str(x.get("asamaAdi") or "")[:100], "weight": x.get("agirlik")}
            for x in (position.get("degerlemeAsamaList") or []) if isinstance(x, dict)
        ],
    }


def _detail_to_candidate(listing, detail, positions):
    guid = str(listing.get("guid") or "").strip()
    if not guid:
        raise KariyerKapisiError("İlan kimliği (GUID) eksik")
    detail_text = _plain_text(detail.get("ilanMetni") or detail.get("ilanAciklama") or "")
    position_texts = []
    position_rows = []
    for position in positions:
        if not isinstance(position, dict):
            continue
        info = _position_info(position)
        position_rows.append(info)
        body = _plain_text(position.get("ilanMetni") or "")
        if body:
            position_texts.append(body)
    combined = "\n\n".join([x for x in [detail_text, *position_texts] if x])[:40000]
    if not combined:
        combined = "Kariyer Kapısı ilan listesinde yer aldı. İlanın tüm koşulları ve başvuru ayrıntıları için resmî ilan sayfasını açın."
    title = str(listing.get("ilanBaslik") or detail.get("ilanBaslik") or "").strip()
    institution = str(listing.get("kurumAdi") or "").strip()
    unit = str(listing.get("birimAdi") or "").strip()
    if unit and unit.casefold() not in institution.casefold():
        institution = f"{institution} – {unit}" if institution else unit
    institution = institution or "Kurum bilgisi Kariyer Kapısı kaydında belirtilmemiş"
    detail_url = _listing_detail_url(guid)
    source_material = "\n".join([detail_text, *position_texts])
    pdf_url = None
    for url, label in _links(detail.get("ilanMetni") or ""):
        parsed = urlparse(url)
        if parsed.path.casefold().endswith(".pdf"):
            pdf_url = url
            break
    start_date = _normal_date(listing.get("basTarih") or listing.get("basvuruBaslangicTarihi"))
    end_date = _normal_date(listing.get("bitTarih") or listing.get("basvuruBitisTarihi"))
    published = _normal_date(listing.get("yayinTarihi") or listing.get("ilanTarihi"))
    all_cities = []
    for position in position_rows:
        for city in position["cities"]:
            if city not in all_cities:
                all_cities.append(city)
    city = all_cities[0] if len(all_cities) == 1 else None
    vacancies = sum(x["vacancy"] or 0 for x in position_rows) or None
    type_value = str(listing.get("ilanTuru") or "").strip() or None
    application_link = str(listing.get("basvuruLinki") or "").strip()
    if application_link and not application_link.startswith("https://"):
        application_link = None
    if str(listing.get("ilanTipi") or "") == "1" or not application_link:
        application_link = detail_url
    rules = _extract_rules(source_material)
    if position_rows:
        rules["position_details"] = [
            {"title": x["title"], "vacancy": x["vacancy"], "education": x["education"],
             "service_class": x["service_class"], "evaluation": x["evaluation"]}
            for x in position_rows
        ]
    return {
        "title": title[:240] or "Kamu personel alım ilanı",
        "institution": institution[:240],
        "description": combined,
        "source_url": detail_url,
        "source_reference_url": detail_url,
        "source_name": SOURCE_NAME,
        "official_url": detail_url,
        "pdf_url": pdf_url,
        "summary_source": "official_html" if len(detail_text) >= 120 else None,
        "eligibility_rules": rules,
        "city": city,
        "deadline": end_date,
        "announcement_start_date": published,
        "application_start_date": start_date,
        "application_end_date": end_date,
        "positions": [x["title"] for x in position_rows if x.get("title")],
        "recruitment_type": type_value,
        "vacancy_count": vacancies,
        "application_method": application_link,
        "last_checked_at": checked_at(),
    }



def _load_mirror_feed():
    """Load the fresh public feed mirrored by the scheduled GitHub Actions runner."""
    if not FEED_URL:
        return None
    response = requests.get(
        FEED_URL,
        headers={"Accept": "application/json", "Cache-Control": "no-cache"},
        timeout=(5, 20),
    )
    response.raise_for_status()
    if len(response.content) > 25_000_000:
        raise KariyerKapisiError("Kariyer Kapısı yedek akışı boyut sınırını aştı")
    try:
        feed = response.json()
    except ValueError as exc:
        raise KariyerKapisiError("Kariyer Kapısı yedek akışı geçerli JSON değil") from exc
    if not isinstance(feed, dict) or feed.get("source") != "Kariyer Kapısı":
        raise KariyerKapisiError("Kariyer Kapısı yedek akışının kaynağı doğrulanamadı")
    updated = feed.get("fetched_at")
    try:
        fetched_at = datetime.fromisoformat(str(updated).replace("Z", "+00:00"))
        if fetched_at.tzinfo is None:
            fetched_at = fetched_at.replace(tzinfo=timezone.utc)
    except (TypeError, ValueError):
        raise KariyerKapisiError("Kariyer Kapısı yedek akışının güncelleme zamanı geçersiz")
    age_seconds = (datetime.now(timezone.utc) - fetched_at.astimezone(timezone.utc)).total_seconds()
    if age_seconds < -300 or age_seconds > 30 * 60 * 60:
        raise KariyerKapisiError("Kariyer Kapısı yedek akışı 30 saatten eski; eski ilanlar kullanılmadı")
    records = feed.get("records")
    if not isinstance(records, list) or len(records) > MAX_LISTINGS:
        raise KariyerKapisiError("Kariyer Kapısı yedek akışındaki ilan listesi geçersiz")
    return feed



def fetch_kariyer_kapisi_announcements(progress_callback=None):
    """Fetch the public active list, then enrich each record with its public detail and positions."""
    key = "KARIYER_KAPISI"

    def report(stage, percent, completed=0, total=0, found_count=None):
        if not progress_callback:
            return
        payload = {"stage": stage, "progress": int(max(0, min(100, percent))),
                   "completed": int(completed), "total": int(total)}
        if found_count is not None:
            payload["found"] = int(found_count)
        try:
            progress_callback(payload)
        except Exception:
            pass

    try:
        mirror_records = {}
        mirror_loaded = False
        total = None
        if FEED_URL:
            try:
                feed = _load_mirror_feed()
                if feed is not None:
                    mirror_loaded = True
                    total = feed.get("total_count")
                    for record in feed.get("records", []):
                        if not isinstance(record, dict):
                            continue
                        listing = record.get("listing")
                        if isinstance(listing, dict) and listing.get("guid"):
                            mirror_records[str(listing["guid"])] = record
                    rows = [record["listing"] for record in feed.get("records", [])
                            if isinstance(record, dict) and isinstance(record.get("listing"), dict)]
            except Exception as mirror_exc:
                print(f"[Kariyer Kapısı] GitHub yedek akışı kullanılamadı: {type(mirror_exc).__name__}: {str(mirror_exc)[:180]}")
        if not mirror_loaded:
            response = _unwrap(_post_json("/ilan/GetIseAlimPage",
                                  {"krM_ID": 0, "searchText": "", "il": "0", "ilanTuru": "0"}))
            rows = _as_list(response)
            total = _total_count(response, rows)
            if not isinstance(response, dict) or not isinstance(response.get("searchIlan"), list):
                raise KariyerKapisiError("Kariyer Kapısı aktif ilan API yanıtında searchIlan listesi bulunamadı")
        rows = _active_rows(rows)
        if not rows and total is None:
            raise KariyerKapisiError("Kariyer Kapısı boş yanıt döndürdü; sıfır ilan olduğu doğrulanamadı")
        if len(rows) > MAX_LISTINGS:
            rows = rows[:MAX_LISTINGS]
        report("listing", 15, len(rows), len(rows), len(rows))
        if not rows:
            _LAST_STATUS[key] = {"last_checked_at": checked_at(), "last_result": "success",
                "candidates_found": 0, "total_count": 0, "pages_checked": 1, "pages_expected": 1,
                "error": None, "sort": "source_default"}
            report("ready", 100, 0, 0, 0)
            return []

        candidates = [None] * len(rows)
        errors = []
        report("details", 20, 0, len(rows), len(rows))

        def read_one(index, listing):
            guid = str(listing.get("guid") or "").strip()
            if not guid:
                raise KariyerKapisiError("İlan listesinde GUID bulunamadı")
            mirrored = mirror_records.get(guid) if mirror_loaded else None
            if mirrored:
                detail = mirrored.get("detail") if isinstance(mirrored.get("detail"), dict) else {}
                positions = mirrored.get("positions") if isinstance(mirrored.get("positions"), list) else []
            else:
                detail = _fetch_detail(guid)
                positions = _fetch_sub_listings(guid)
            return _detail_to_candidate(listing, detail, positions)

        with ThreadPoolExecutor(max_workers=MAX_DETAIL_WORKERS) as pool:
            futures = {pool.submit(read_one, i, row): i for i, row in enumerate(rows)}
            completed = 0
            for future in as_completed(futures):
                index = futures[future]
                try:
                    candidates[index] = future.result()
                except Exception as exc:
                    listing = rows[index]
                    guid = str(listing.get("guid") or "").strip()
                    if guid:
                        url = _listing_detail_url(guid)
                        candidates[index] = {
                            "title": str(listing.get("ilanBaslik") or "Kamu personel alım ilanı")[:240],
                            "institution": str(listing.get("kurumAdi") or listing.get("birimAdi") or "Kurum bilgisi doğrulanamadı")[:240],
                            "description": "İlan Kariyer Kapısı aktif listesinde bulundu; ayrıntı servisi bu taramada okunamadı. Başvuru kararı vermeden önce resmî ilan sayfasının tamamını inceleyin.",
                            "source_url": url, "source_reference_url": url, "source_name": SOURCE_NAME,
                            "official_url": url, "pdf_url": None, "eligibility_rules": {},
                            "city": None, "deadline": _normal_date(listing.get("bitTarih")),
                            "announcement_start_date": _normal_date(listing.get("yayinTarihi")),
                            "application_start_date": _normal_date(listing.get("basTarih")),
                            "application_end_date": _normal_date(listing.get("bitTarih")),
                            "positions": [], "recruitment_type": listing.get("ilanTuru"),
                            "vacancy_count": None, "application_method": url,
                            "last_checked_at": checked_at(),
                        }
                    errors.append(f"{guid or 'GUID yok'}: {type(exc).__name__}: {str(exc)[:180]}")
                completed += 1
                report("details", 20 + 70 * completed / max(1, len(rows)), completed, len(rows), len(rows))

        candidates = [x for x in candidates if x]
        complete = len(candidates) == len(rows) and not errors
        _LAST_STATUS[key] = {
            "last_checked_at": checked_at(),
            "last_result": "success" if complete else "partial",
            "candidates_found": len(candidates),
            "total_count": total if total is not None else len(rows),
            "pages_checked": 1, "pages_expected": 1,
            "error": None if complete else " | ".join(errors[:20]),
            "sort": "source_default",
        }
        report("ready", 95, len(candidates), len(candidates), len(candidates))
        return candidates
    except Exception as exc:
        _LAST_STATUS[key] = {"last_checked_at": checked_at(), "last_result": "error",
            "candidates_found": 0, "total_count": None, "pages_checked": 0, "pages_expected": None,
            "error": f"{type(exc).__name__}: {str(exc)[:500]}", "sort": "source_default"}
        raise


def normalize_public_record(listing, detail, positions=None):
    """Normalize one public browser-fetched Kariyer Kapısı record."""
    if not isinstance(listing, dict) or not isinstance(detail, dict):
        raise KariyerKapisiError("İlan ve detay verisi nesne olmalıdır")
    guid = str(listing.get("guid") or "").strip()
    if not guid or len(guid) > 100:
        raise KariyerKapisiError("Geçersiz Kariyer Kapısı ilan GUID değeri")
    return _detail_to_candidate(listing, detail, positions if isinstance(positions, list) else [])


def mark_browser_scan_status(total_count, candidates_count, error=None):
    _LAST_STATUS["KARIYER_KAPISI"] = {
        "last_checked_at": checked_at(),
        "last_result": "partial" if error else "success",
        "candidates_found": int(candidates_count),
        "total_count": int(total_count),
        "pages_checked": 1,
        "pages_expected": 1,
        "error": str(error)[:1000] if error else None,
        "sort": "source_default",
    }


def source_status():
    last = _LAST_STATUS.get("KARIYER_KAPISI", {})
    return [{
        "key": "KARIYER_KAPISI",
        "name": SOURCE_NAME,
        "url": LIST_URL,
        "mode": "Kariyer Kapısı'nın herkese açık ilan listesi ve ilan/pozisyon detay servisleri; e-Devlet girişi gerektirmez",
        "last_checked_at": last.get("last_checked_at"),
        "last_result": last.get("last_result", "not_checked"),
        "candidates_found": last.get("candidates_found", 0),
        "total_count": last.get("total_count"),
        "pages_checked": last.get("pages_checked", 0),
        "pages_expected": last.get("pages_expected"),
        "error": last.get("error"),
        "sort": last.get("sort", "source_default"),
    }]
