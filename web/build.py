#!/usr/bin/env python3
"""Build a server-rendered, SEO-friendly KamuPusula site from the public API.

The build intentionally fails if the live listings API cannot be read. This prevents
an API outage from silently publishing an empty sitemap and deleting job pages.
"""
from __future__ import annotations

# Kadro Atlası curated listing refresh 2026-12-10
import html, json, os, re, sys, time, unicodedata
from collections import Counter, defaultdict
from datetime import datetime, date, timedelta
from zoneinfo import ZoneInfo
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.error import URLError, HTTPError
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parent
OUT = Path(os.getenv("PUBLISH_DIR", ROOT.parent / "public"))
BASE = os.getenv("SITE_URL", "https://kamupusula.onrender.com").rstrip("/")
API = os.getenv("API_URL", "https://kamupusula-api.onrender.com").rstrip("/")
BUILD_API = os.getenv("BUILD_API_URL", API).rstrip("/")
CLIENT_API = os.getenv("CLIENT_API_URL", API).rstrip("/")
PRIVACY_URL = BASE + "/gizlilik/"
APP_URL = os.getenv("APP_URL", "")
ADSENSE_CLIENT = "ca-pub-6778423087693284"
TODAY = date.today().isoformat()

def today_local():
    return datetime.now(ZoneInfo('Europe/Istanbul')).date()


def icon_svg(name):
    """Return a Lucide placeholder only for an explicitly supported, semantically matched icon."""
    aliases = {"clock": "clock-3", "refresh": "refresh-cw"}
    allowed = {
        "search", "map-pin", "check", "refresh-cw", "compass", "building-2",
        "arrow-up-right", "calendar-days", "bookmark", "clock-3", "menu",
        "file-text", "external-link", "heart", "sliders-horizontal", "bell",
        "graduation-cap", "briefcase-business", "filter", "chevron-right",
        "landmark", "shield-check", "heart-pulse", "building",
    }
    icon_name = aliases.get(str(name or "").strip(), str(name or "").strip())
    if icon_name not in allowed:
        return ""
    return (
        '<i class="ui-icon" data-lucide="' + icon_name
        + '" aria-hidden="true" style="width:18px;height:18px;vertical-align:middle"></i>'
    )

def esc(value):
    return html.escape(str(value if value is not None else ""), quote=True)

def slugify(value):
    value = unicodedata.normalize("NFKD", str(value or "").casefold())
    value = "".join(ch for ch in value if not unicodedata.combining(ch))
    value = value.replace("ı", "i")
    value = re.sub(r"[^a-z0-9]+", "-", value).strip("-")
    return value[:85] or "kamu-ilani"

def fold(value):
    value = unicodedata.normalize("NFKD", str(value or "").casefold())
    value = "".join(ch for ch in value if not unicodedata.combining(ch)).replace("ı", "i")
    return re.sub(r"[^a-z0-9]+", " ", value).strip()

def date_label(value):
    if not value:
        return "Belirtilmemiş"
    s = str(value)[:10]
    try:
        return datetime.strptime(s, "%Y-%m-%d").strftime("%d.%m.%Y")
    except ValueError:
        return esc(value)

def relative_date_label(value):
    # Always show the source publication date as a calendar date, never an age.
    return date_label(value) if parsed_date(value) else "Yayın tarihi belirtilmemiş"

def job_education(job):
    rules = job_rule_data(job)
    vals = rules.get("education_levels") or job.get("education_levels") or []
    if isinstance(vals, str): vals = [x.strip() for x in re.split(r"[,;/|]", vals) if x.strip()]
    raw_values = ", ".join(str(x) for x in vals if x)
    title = fold(job.get("title") or "")
    if any(term in title for term in ("ogretim uyesi", "profesor", "docent", "doktor ogretim uyesi")):
        return raw_values or "Belirtilmemiş"
    score_values = rules.get("kpss_score_types") or job.get("kpss_score_types") or []
    if isinstance(score_values, str): score_values = re.split(r"[,;/|]", score_values)
    score_codes = {str(x).upper().strip() for x in score_values}
    mapped = {"P3": "Lisans", "P93": "Ön lisans", "P94": "Lise"}
    mapped_levels = list(dict.fromkeys(mapped[x] for x in ("P3", "P93", "P94") if x in score_codes))
    if mapped_levels:
        return ", ".join(mapped_levels)
    return raw_values or "Belirtilmemiş"

def job_education_filter(job):
    raw = fold(job_education(job))
    levels = []
    if any(x in raw for x in ("lise","ortaogretim")): levels.append("lise")
    if "onlisans" in raw or "on lisans" in raw or "on egitim" in raw: levels.append("on lisans")
    remaining = raw.replace("on lisans", "").replace("onlisans", "")
    if "lisans" in remaining.split(): levels.append("lisans")
    return " ".join(levels) or "belirtilmemis"

def timestamp_label(value):
    if not value: return "Kontrol zamanı yok"
    raw = str(value).strip()
    try:
        dt = datetime.fromisoformat(raw.replace("Z","+00:00"))
        if dt.tzinfo is None: dt = dt.astimezone()
        return dt.astimezone(ZoneInfo("Europe/Istanbul")).strftime("%d.%m.%Y %H:%M")
    except Exception:
        return date_label(raw)

def job_kpss(job):
    rules = job.get("eligibility_rules") or {}
    if isinstance(rules, str):
        try: rules = json.loads(rules)
        except Exception: rules = {}
    vals = rules.get("kpss_score_types") or job.get("kpss_score_types") or []
    if isinstance(vals, str): vals = [x.strip() for x in re.split(r"[,;/|]", vals) if x.strip()]
    return ", ".join(str(x) for x in vals if x) or "Belirtilmemiş"



def job_rule_data(job):
    rules = job.get("eligibility_rules") or {}
    if isinstance(rules, str):
        try: rules = json.loads(rules)
        except Exception: rules = {}
    return rules if isinstance(rules, dict) else {}


def job_source_text(job):
    # The API exposes the full text extracted from official PDF/HTML notices
    # separately from the short listing description. Include it in every
    # text-based eligibility extractor so minimum KPSS scores are not missed.
    fields = ("description", "ai_readable_content", "requirements", "application_method")
    return " ".join(str(job.get(k) or "") for k in fields)

def job_education(job):
    rules = job_rule_data(job)
    values = []
    def add_values(value):
        if isinstance(value, str):
            values.extend(x.strip() for x in re.split(r"[,;/|]", value) if x.strip())
        elif isinstance(value, (list, tuple)):
            for item in value:
                if isinstance(item, dict):
                    add_values(item.get("education_levels") or item.get("required_education") or item.get("education") or item.get("level") or "")
                elif item not in (None, ""):
                    values.append(str(item).strip())
        elif isinstance(value, dict):
            add_values(value.get("education_levels") or value.get("required_education") or value.get("education") or value.get("level") or "")
    add_values(rules.get("education_levels") or job.get("education_levels") or [])
    for collection in (rules.get("position_details"), rules.get("positions"), job.get("positions")):
        if isinstance(collection, dict):
            collection = [collection]
        if not isinstance(collection, (list, tuple)):
            continue
        for position in collection:
            if isinstance(position, dict):
                add_values(position.get("education_levels") or position.get("required_education") or position.get("education") or position.get("education_level") or "")
    if values:
        return ", ".join(dict.fromkeys(x for x in values if x))
    score_values = rules.get("kpss_score_types") or job.get("kpss_score_types") or []
    if isinstance(score_values, str):
        score_values = re.split(r"[,;/|]", score_values)
    score_codes = {str(x).upper().strip() for x in score_values if x}
    mapped = {"P3": "Lisans", "P93": "Ön lisans", "P94": "Lise"}
    mapped_levels = [mapped[x] for x in ("P3", "P93", "P94") if x in score_codes]
    if mapped_levels:
        return ", ".join(mapped_levels)
    raw = fold(job_source_text(job))
    found = []
    patterns = (
        (("ortaogretim", "orta ogretim", "lise", "meslek lisesi"), "Lise"),
        (("onlisans", "on lisans", "iki yillik"), "Ön lisans"),
        (("lisans mezunu", "lisans program", "lisans duzey", "universitelerin lisans"), "Lisans"),
        (("yuksek lisans",), "Yüksek lisans"),
        (("doktora",), "Doktora"),
    )
    for needles, label in patterns:
        if any(term in raw for term in needles):
            found.append(label)
    return ", ".join(found) if found else "İlanda belirtilmemiş"

def job_age_limit(job):
    rules = job_rule_data(job)
    for key in ("age_limit", "age_requirement", "age_condition", "yas_sarti"):
        value = rules.get(key) or job.get(key)
        if value:
            return str(value)
    min_age = rules.get("age_min") or rules.get("minimum_age") or rules.get("min_age") or job.get("minimum_age") or job.get("min_age")
    max_age = rules.get("age_max") or rules.get("maximum_age") or rules.get("max_age") or job.get("maximum_age") or job.get("max_age")
    if min_age and max_age: return f"{min_age}-{max_age} yaş"
    if min_age: return f"En az {min_age} yaş"
    if max_age: return f"En fazla {max_age} yaş"
    match = re.search(r"(?i)(?:18|20|21|25|30|35|40|45|50|55|60)\s*yaş[^.\n]{0,100}", job_source_text(job))
    return re.sub(r"\s+", " ", match.group(0)).strip() if match else "Belirtilmemiş"

def job_kpss_label(job):
    rules = job_rule_data(job)
    title = fold(job.get("title") or "")
    if any(term in title for term in ("ogretim uyesi", "profesor", "docent", "doktor ogretim uyesi")):
        return "KPSS'siz"
    if rules.get("kpss_required") is False or job.get("kpss_required") is False:
        return "KPSS'siz"
    values = job_kpss(job)
    if values != "Belirtilmemiş":
        return values
    text = fold(job_source_text(job))
    explicit_free = ("kpss siz", "kpss sizdir", "kpss siz olarak", "kpss puani aranmaz", "kpss puani istenmez", "kpss puani istenmemektedir", "kpss sarti aranmaz", "kpss sarti aranmaksizin", "kpss sarti aranmamaktadir", "kpss sarti yoktur", "kpss olmadan")
    return "KPSS'siz" if any(term in text for term in explicit_free) else "Belirtilmemiş"


def job_kpss_min_score(job):
    rules = job_rule_data(job)
    title = fold(job.get("title") or "")
    if any(term in title for term in ("ogretim uyesi", "profesor", "docent", "doktor ogretim uyesi")):
        return "Yok"
    if rules.get("kpss_required") is False or job.get("kpss_required") is False:
        return "Yok"
    value = rules.get("kpss_min_score")
    if value is None:
        value = rules.get("min_kpss_score", rules.get("minimum_kpss_score"))
    if value in (None, ""):
        return "Belirtilmemiş"
    try:
        number = float(value)
        return f"En az {int(number) if number.is_integer() else number}"
    except (TypeError, ValueError):
        return str(value)


def job_age_limit(job):
    rules = job_rule_data(job)
    for key in ("age_limit", "age_requirement", "age_condition", "yas_sarti"):
        value = rules.get(key) or job.get(key)
        if value:
            return str(value)
    min_age = rules.get("minimum_age") or rules.get("min_age") or job.get("minimum_age") or job.get("min_age")
    max_age = rules.get("maximum_age") or rules.get("max_age") or job.get("maximum_age") or job.get("max_age")
    if min_age and max_age:
        return f"{min_age}-{max_age} yaş"
    if min_age:
        return f"En az {min_age} yaş"
    if max_age:
        return f"En fazla {max_age} yaş"
    return "Belirtilmemiş"


def job_residency(job):
    rules = job_rule_data(job)
    if rules.get("residency_required") is False or rules.get("residence_required") is False:
        return "İkamet şartı yok"
    for key in ("residency_requirement", "residence_requirement", "residency_condition", "residency", "residence", "ikamet_sarti", "ikamet"):
        value = rules.get(key) or job.get(key)
        if value:
            return str(value)
    if rules.get("residency_required") is True or job.get("residency_required") is True:
        return "İkamet şartı var (il belirtilmemiş)"
    text = job_source_text(job)
    match = re.search(r"(?i)([^.!?]{0,70}(?:ikamet|adres kaydı)[^.!?]{0,90})", text)
    return re.sub(r"\s+", " ", match.group(1)).strip() if match else "Belirtilmemiş"


def job_source_is_official(value):
    """Only HTTPS institutional domains are labeled official."""
    raw = safe_http_url(value)
    if not raw:
        return False
    try:
        parsed = urlparse(raw)
        host = (parsed.hostname or "").lower().rstrip(".")
        return parsed.scheme.lower() == "https" and any(host == suffix or host.endswith("." + suffix) for suffix in ("gov.tr", "edu.tr", "bel.tr", "k12.tr"))
    except Exception:
        return False

def job_source_label(job):
    links = job.get("source_links") if isinstance(job.get("source_links"), list) else []
    if job_source_is_official(job.get("source_url")) or any(
        isinstance(x, dict) and job_source_is_official(x.get("source_url")) for x in links
    ):
        return "Resmî kurum sayfası doğrulandı"
    if safe_http_url(job.get("source_url")):
        return "Kaynak bağlantısı (resmîliği doğrulanmadı)"
    if any(isinstance(x, dict) and safe_http_url(x.get("source_url")) for x in links):
        return "Kaynak bağlantısı mevcut (resmîliği doğrulanmadı)"
    return "Kaynak bağlantısı eksik"

def job_has_source(job):
    links = job.get("source_links") if isinstance(job.get("source_links"), list) else []
    return bool(safe_http_url(job.get("source_url")) or any(
        isinstance(x, dict) and safe_http_url(x.get("source_url")) for x in links
    ))

def job_vacancy_label(job):
    value = job.get("vacancy_count")
    return "Belirtilmemiş" if value in (None, "") else str(value)


def job_kpss_label(job):
    rules = job_rule_data(job)
    if rules.get("kpss_required") is False or job.get("kpss_required") is False:
        return "KPSS'siz"
    values = job_kpss(job)
    if values != "Belirtilmemiş":
        return values
    raw = fold(job_source_text(job))
    free_terms = ("kpss siz", "kpss puani aranmaz", "kpss puani istenmez", "kpss sarti aranmaz", "kpss sarti yoktur", "kpss olmadan")
    if any(term in raw for term in free_terms):
        return "KPSS'siz"
    types = sorted(set(re.findall(r"\bP[1-9]\b", job_source_text(job).upper())))
    return ", ".join(types) if types else "Belirtilmemiş"

def job_kpss_min_score(job):
    """Extract only an actual KPSS admission threshold, not the exam success average."""
    rules = job_rule_data(job)
    raw = job_source_text(job)
    number = r"(\d{2,3}(?:[,.]\d+)?)"
    patterns = (
        rf"(?i)KPSS[^.\n;]{{0,180}}?(?:en az|asgari|taban|minimum)\s*[:：]?\s*{number}",
        rf"(?i)(?:en az|asgari|taban|minimum)\s*[:：]?\s*{number}\s*(?:KPSS|puan)",
        rf"(?i)KPSS[^.\n;]{{0,180}}?{number}\s*(?:puan(?:ı|inin|ının|indan|ından)?\s*)?(?:ve üzeri|ve yukarısı|ve üstü|olması|olmak|altında olmamak)",
        rf"(?i){number}\s*puan(?:ı|indan|ından)?\s*(?:ve üzeri|ve yukarısı|ve üstü|altında olmamak|az olmamak)",
        rf"(?i)KPSS[^.\n;]{{0,180}}?{number}\s*(?:puanından|puanindan)\s*(?:az|düşük|dusuk)\s*olmamak",
    )
    average_scores = set()
    for pattern in patterns:
        for match in re.finditer(pattern, raw):
            try:
                score = float(match.group(1).replace(",", "."))
            except (TypeError, ValueError):
                continue
            if not 0 <= score <= 100:
                continue
            left = max(raw.rfind(mark, 0, match.start()) for mark in (".", "!", "?", "\\n", ";")) + 1
            stops = [raw.find(mark, match.end()) for mark in (".", "!", "?", "\\n", ";")]
            stops = [position for position in stops if position >= 0]
            right = min(stops) if stops else len(raw)
            context = fold(raw[left:right])
            # A KPSS + oral-exam arithmetic average is a final success rule,
            # not the minimum KPSS score required to apply.
            if "ortalama" in context and ("sinav" in context or "aritmetik" in context):
                average_scores.add(score)
                continue
            return f"En az {int(score) if score.is_integer() else score}"

    if rules.get("kpss_required") is False or job.get("kpss_required") is False:
        return "Yok"
    value = rules.get("kpss_min_score")
    if value in (None, ""):
        value = rules.get("min_kpss_score")
    if value in (None, ""):
        value = rules.get("minimum_kpss_score")
    if value not in (None, ""):
        try:
            score = float(value)
            # Do not relabel a structured value if its only source occurrence
            # is the final exam average.
            if score in average_scores:
                return "Belirtilmemiş"
            return f"En az {int(score) if score.is_integer() else score}"
        except (TypeError, ValueError):
            return str(value)
    return "Belirtilmemiş"

def job_department_label(job):
    rules = job_rule_data(job)
    values = rules.get("departments") or job.get("departments") or []
    if isinstance(values, str):
        values = [x.strip(" \\t\\r\\n;,.") for x in re.split(r"\\s*(?:[,;|]|\\s+\\/\\s+)\\s*", values) if x.strip(" \\t\\r\\n;,.")]
    elif isinstance(values, (list, tuple)):
        values = [str(x).strip() for x in values if x not in (None, "")]
    else:
        values = []
    if not values:
        match = re.search(r"(?i)([^.\\n]{0,100}(?:bölümünden|programından|mezunu|mezun olmak)[^.\\n]{0,100})", job_source_text(job))
        values = [re.sub(r"\s+", " ", match.group(1)).strip()] if match else []
    # The home card is a compact preview, not a substitute for the full notice.
    # Long eligibility clauses and large department lists belong on the detail page.
    if not values:
        return "Belirtilmemiş"
    if len(values) > 3 or any(len(value) > 100 for value in values):
        return "İlan içerisine bakınız"
    return ", ".join(values)

def job_city_label(job):
    raw = str(job.get("city") or "").strip()
    if raw:
        return raw
    text = job_source_text(job)
    # Preserve both a named duty location and a wider region when the notice
    # explicitly allows assignment across multiple provinces.
    region = re.search(r"\b(TR\s*\d{2}\s*(?:Bölgesi)?)\b", text, re.I)
    office = re.search(r"\b([A-ZÇĞİÖŞÜ][a-zçğıöşü]+)\s+(?:Yatırım Destek Ofisi|Hizmet Birimi|Bölge Müdürlüğü)", text)
    if office and region:
        return f"{office.group(1)} / {region.group(1).replace('  ', ' ').strip()}"
    for pattern in (
        r"(?i)(?:görev|çalışma|istihdam)\s+yeri\s*[:：-]\s*([^.;\n]{2,100})",
        r"(?i)(?:görev yapacağı|çalışacağı|istihdam edileceği)\s+(?:il|yer)\s*[:：-]?\s*([^.;\n]{2,100})",
        r"\b([A-ZÇĞİÖŞÜ][a-zçğıöşü]+)\s+ilinde\s+(?:görev|çalış|istihdam)",
    ):
        match = re.search(pattern, text)
        if match:
            return re.sub(r"\s+", " ", match.group(1) if match.lastindex else match.group(0)).strip()
    return "Belirtilmemiş"

def job_application_period(job):
    start = parsed_date(job.get("application_start_date"))
    end = parsed_date(job.get("application_end_date") or job.get("deadline"))
    if start and end:
        return f"{date_label(start)} – {date_label(end)}"
    if start:
        return f"{date_label(start)} tarihinden itibaren"
    if end:
        return f"Son gün {date_label(end)}"
    return "Tarih belirtilmemiş"

def job_institution_type(job):
    raw = str(job.get("institution_type") or "").strip()
    text = fold(raw + " " + job_institution_label(job))
    if "kurumlara gore" in text or "belirtilmemis" in text: raw = ""
    if "belediye sirket" in text or ("belediye" in text and " a s " in (" "+text+" ")): return "Belediye şirketi"
    if "universite" in text: return "Üniversite"
    if "belediye" in text: return "Belediye"
    if "bakanlik" in text: return "Bakanlık"
    if "valilik" in text or "kaymakamlik" in text: return "Mülki idare"
    if "anonim sirket" in text or "limited sirket" in text or " ltd " in (" "+text+" ") or " a s " in (" "+text+" ") or " company " in (" "+text+" "): return "Şirket tüzel kişiliği"
    return raw or "Kurum türü belirtilmemiş"

def job_institution_label(job):
    raw = re.sub(r"\s+", " ", str(job.get("institution") or "").strip())
    generic = {"kurumlara gore", "kurumlara göre", "kamu kurumu", "kurum bilgisi", "belirtilmemis", "belirtilmemiş"}
    if raw and fold(raw) not in {fold(x) for x in generic}: return raw
    title = str(job.get("title") or "")
    source = job_source_text(job)
    match = re.search(r"(?i)kurum\s*[:：-]\s*([^\n.;]{3,100})", source)
    if match and fold(match.group(1)) not in {fold(x) for x in generic}: return re.sub(r"\s+", " ", match.group(1)).strip()
    for token, name in ((r"İçişleri", "İçişleri Bakanlığı"), (r"Doğa Koruma|Millî Parklar", "Doğa Koruma ve Millî Parklar Genel Müdürlüğü"), (r"DSİ", "Devlet Su İşleri Genel Müdürlüğü"), (r"Boğaziçi", "Boğaziçi Üniversitesi")):
        if re.search(token, title, re.I): return name
    return "Kurum adı kaynakta belirtilmemiş"


def clean_job_title(value):
    title = re.sub(r"\s+", " ", str(value or "Kamu personel alımı")).strip()
    title = re.sub(r"(?i)\s+(?:edilecektir|yapılacaktır|alınacaktır)\s+20\d{2}.*$", "", title)
    title = re.sub(r"(?i)\s+edilecektir\s*$", "", title)
    title = re.sub(r"(?i)\bDAİRE\b", "Daire", title)
    title = re.sub(r"(?i)\bBEDEN İŞÇİ(?:Sİ)?\s+ALIMI\b", "Beden İşçisi Alımı", title)
    return title.strip(" -–—:;,. ") or "Kamu personel alımı"


def deadline_badge(value):
    d = parsed_date(value)
    if not d: return '<span class="deadline-badge neutral">Son tarih belirtilmemiş</span>'
    days = (d - today_local()).days
    if days < 0: return '<span class="deadline-badge neutral">Süresi dolmuş olabilir</span>'
    if days == 0: return '<span class="deadline-badge urgent">Bugün son gün</span>'
    if days == 1: return '<span class="deadline-badge urgent">1 gün kaldı</span>'
    return f'<span class="deadline-badge">{days} gün kaldı</span>'

def paragraphs(value):
    text = str(value or "").strip()
    # Strip unrelated community/forum promos captured from the source site's footer.
    text = re.sub(r"\bYeni\s+MemurJet\s+Forum\s+açıldı[\s\S]{0,500}?\bForuma\s+göz\s+at\b[\s\S]{0,100}", " ", text, flags=re.I)
    if not text:
        return "<p>İlanın ayrıntılı açıklaması kaynak sayfada yer almaktadır. Başvuru öncesinde resmî duyuruyu mutlaka inceleyin.</p>"
    chunks = re.split(r"\n\s*\n|\r\n", text)
    return "".join("<p>" + esc(x).replace("\n", "<br>") + "</p>" for x in chunks if x.strip())

def ai_summary_html(value):
    """Render imported notice text as readable facts and paragraphs, never raw field dumps."""
    lines = [line.strip() for line in str(value or "").splitlines() if line.strip()]
    hidden = {"ilan türü", "son başvuru", "son başvuru tarihi", "başvuru başlangıcı",
              "başvuru başlangıç tarihi", "kontenjan", "ilan tarihi"}
    paired = hidden | {"sınav türü", "sınav şekli", "öğrenim düzeyi", "öğrenim durumu",
                       "bölüm", "başvuru yeri", "başvuru yöntemi", "başvuru şekli",
                       "başvuru adresi", "çalışma şekli", "deneyim", "yabancı dil şartı",
                       "gerekli belgeler", "başvuru belgeleri", "özel şartlar"}
    facts, body = [], []
    i = 0
    while i < len(lines):
        line = lines[i]
        i += 1
        if re.search(r"\b\d+\s*gün\s*kaldı\b", line, re.I) and len(line) < 100:
            continue
        match = re.match(r"^([^:：]{2,55})\s*[:：]\s*(.+)$", line)
        if match:
            key = match.group(1).strip().casefold()
            if key in hidden:
                continue
            if key in paired:
                facts.append((match.group(1).strip(), match.group(2).strip()))
                continue
        key = line.rstrip(":：").strip().casefold()
        if key in paired and i < len(lines):
            next_value = lines[i]
            i += 1
            if key not in hidden:
                facts.append((line.rstrip(":："), next_value))
            continue
        body.append(line)
    output = []
    if facts:
        output.append('<div class="notice-inline-facts">' + "".join(
            '<div class="notice-inline-fact"><b>' + esc(label) + '</b><span>' + esc(value) + '</span></div>'
            for label, value in facts) + '</div>')
    paragraph = []
    def flush():
        if paragraph:
            output.append("<p>" + esc(" ".join(paragraph)) + "</p>")
            paragraph.clear()
    for line in body:
        if line.startswith("## "):
            flush()
            output.append("<h3>" + esc(line[3:]) + "</h3>")
        elif line.startswith(("- ", "* ", "• ")):
            flush()
            output.append("<ul><li>" + esc(line[2:]) + "</li></ul>")
        else:
            paragraph.append(line)
    flush()
    return "".join(output) or "<p>İlanın açıklama metni kaynakta ayrı bir bölüm olarak bulunmuyor. Temel bilgiler yukarıdaki ilan kartlarında listelenmiştir. Ayrıntılı koşullar için kaynak duyuruyu inceleyin.</p>"

class ListingCompletenessError(RuntimeError):
    """Raised when the API's hard result cap prevents a complete static build."""


# Rebuild v4: include the latest verified announcements and their editorial copy.
def fetch_listings():
    last = None
    for attempt in range(8):
        try:
            req = Request(BUILD_API + "/listings", headers={"Accept": "application/json", "User-Agent": "KamuPusulaSiteBuilder/1.0"})
            with urlopen(req, timeout=35) as response:
                if response.status != 200:
                    raise RuntimeError(f"API HTTP {response.status}")
                data = json.loads(response.read().decode("utf-8"))
                if not isinstance(data, list):
                    raise RuntimeError("API /listings yanıtı liste değil")
                if len(data) >= 200:
                    raise ListingCompletenessError(
                        "API /listings 200 kayıt sınırına ulaştı. Toplam kayıt sayısı doğrulanamadığı için eksik ilanlarla statik yayın yapılmadı."
                    )
                try:
                    editorial_req = Request(BUILD_API + "/public/editorial-articles",
                        headers={"Accept": "application/json", "User-Agent": "KamuPusulaSiteBuilder/1.0"})
                    with urlopen(editorial_req, timeout=25) as editorial_response:
                        editorial_rows = json.loads(editorial_response.read().decode("utf-8"))
                    by_id = {str(item.get("id")): item for item in data}
                    for editorial in editorial_rows if isinstance(editorial_rows, list) else []:
                        target = by_id.get(str(editorial.get("id")))
                        if target:
                            for field in ("editorial_article", "editorial_content",
                                          "editorial_article_status", "editorial_article_word_count",
                                          "seo_title", "seo_description", "seo_keywords"):
                                if editorial.get(field) not in (None, "", {}, []):
                                    target[field] = editorial[field]
                except Exception as editorial_error:
                    print(f"Editoryal içerik servisi okunamadı: {editorial_error}", flush=True)
                return data
        except ListingCompletenessError:
            raise
        except Exception as exc:
            last = exc
            print(f"API bağlantısı {attempt+1}/8 başarısız: {exc}", flush=True)
            if attempt < 7:
                time.sleep(min(12, 3 + attempt * 2))
    raise RuntimeError(f"Yayın güvenliği için derleme durduruldu; ilan API'sine erişilemiyor: {last}")

def fetch_news():
    """Read published administrator-managed news; site build stays safe if there are no articles."""
    try:
        req = Request(BUILD_API + "/news?limit=100", headers={"Accept": "application/json", "User-Agent": "KamuPusulaSiteBuilder/1.0"})
        with urlopen(req, timeout=20) as response:
            data = json.loads(response.read().decode("utf-8"))
        if not isinstance(data, list):
            return []
        unique, seen = [], set()
        for item in data:
            key = fold(item.get("slug") or item.get("title") or "")
            if not key or key in seen:
                continue
            seen.add(key)
            unique.append(item)
        return unique
    except Exception as exc:
        print(f"Haber API'si okunamadı; canlı haber akışı istemci tarafından yüklenecek: {exc}", flush=True)
        return []


def job_url(job):
    # Canonical, pre-rendered SEO URL. Keep this for generated detail pages and sitemap.
    return "/ilan/" + slugify(job.get("title")) + "-" + str(job.get("id")) + "/"


def detail_url(job):
    # Stable runtime route: works for new bot-imported listings without rebuilding
    # an individual slug page, and remains valid when a title/slug changes.
    listing_id = str(job.get("id") or "").strip()
    return "/ilan-detay/?id=" + esc(listing_id) if listing_id.isdigit() else "/ilanlar/"


def deadline_ribbon_markup(jobs, today=None):
    """Render deadlines in the next seven local calendar days with a real clock icon."""
    today = today or today_local()
    deadline_items = []
    for job in jobs:
        end = parsed_date(job.get("application_end_date") or job.get("deadline"))
        if end and today <= end <= today + timedelta(days=7):
            deadline_items.append((end, job))
    deadline_items.sort(key=lambda item: (item[0], str(item[1].get("title") or "")))
    deadline_cards = []
    for end, job in deadline_items[:10]:
        end_ts = int(datetime.combine(end, datetime.max.time(), tzinfo=ZoneInfo("Europe/Istanbul")).timestamp())
        days_left = (end - today).days
        countdown = "Bugün son gün" if days_left == 0 else f"{days_left} gün kaldı"
        deadline_cards.append(
            f'<a class="deadline-tile" href="{job_url(job)}" data-deadline-ts="{end_ts}">'
            f'<span class="deadline-tile-label">{esc(job.get("institution") or "Kamu kurumu")}</span>'
            f'<strong>{esc(job.get("title") or "Personel alımı")}</strong>'
            f'<span class="deadline-tile-time">{countdown}</span></a>'
        )
    if not deadline_cards:
        return ""
    return (
        f'<section class="deadline-ribbon" aria-label="Son 7 günde başvurusu bitecek ilanlar">'
        f'<div class="deadline-ribbon-head"><div><b>{icon_svg("clock")} Son 7 günde başvurusu bitiyor</b>'
        f'<small>Başvuru süresi önümüzdeki 7 gün içinde dolacak ilanlar</small></div>'
        f'<a href="/ilanlar/">Tüm ilanlar →</a></div>'
        f'<div class="deadline-ribbon-track">{"".join(deadline_cards)}</div></section>'
    )

def job_text(job):
    return str(job.get("description") or "").strip()

def parsed_date(value):
    if not value:
        return None
    raw = str(value).strip()[:10]
    for fmt in ("%Y-%m-%d", "%d.%m.%Y", "%d-%m-%Y", "%Y/%m/%d"):
        try:
            return datetime.strptime(raw, fmt).date()
        except ValueError:
            pass
    return None

def job_publication_date(job):
    # Only a real, non-future publication date from the notice is sortable as "new".
    published = parsed_date(job.get('announcement_start_date') or job.get('published_at') or job.get('publication_date') or job.get('date_published'))
    if not published:
        raw = job_source_text(job)
        match = re.search(
            r"(?i)(?:ilan|yayın|duyuru)\s+tarihi\s*[:：-]?\s*(\d{1,2}[./-]\d{1,2}[./-]\d{4}|\d{4}-\d{2}-\d{2})",
            raw,
        )
        if match:
            published = parsed_date(match.group(1).replace("/", "."))
    return published if published and published <= today_local() else None

def job_publication_sort_key(job):
    published = job_publication_date(job)
    return (published is None, -(published.toordinal() if published else 0), -int(job.get('id') or 0))

def job_modified_date(job):
    # Only use source/content modification fields; never pretend a crawl/check date is a content update.
    for key in ("content_updated_at", "source_updated_at", "updated_at", "modified_at", "last_modified_at"):
        value = job.get(key)
        if value:
            parsed = parsed_date(value)
            if parsed:
                return parsed
    return None

def safe_http_url(value):
    """Accept only absolute HTTP(S) links before rendering external source anchors."""
    raw = str(value or "").strip()
    if not raw or any(ord(ch) < 32 for ch in raw):
        return ""
    try:
        parsed = urlparse(raw)
        if parsed.scheme.lower() not in ("http", "https") or not parsed.hostname or not parsed.netloc:
            return ""
        if parsed.username or parsed.password:
            return ""
        return raw
    except (TypeError, ValueError):
        return ""


def job_is_live(job):
    # Exclude cancelled and expired listings. A date-only deadline remains valid until 23:59 Istanbul time.
    statuses = " ".join(str(job.get(k) or "") for k in ("status", "publication_status", "state"))
    status = fold(statuses)
    if any(term in status for term in ("expired", "inactive", "cancelled", "canceled", "pasif", "iptal", "kaldirildi", "yayindan kaldirildi")):
        return False
    deadline = parsed_date(job.get("application_end_date") or job.get("deadline"))
    if not deadline:
        return True
    today = today_local()
    if deadline < today:
        return False
    if deadline > today:
        return True
    closing_time = None
    for key in ("application_end_time", "deadline_time", "closing_time", "last_application_time"):
        match = re.search(r"(?<!\d)([01]?\d|2[0-3])[:.]([0-5]\d)(?!\d)", str(job.get(key) or ""))
        if match:
            closing_time = (int(match.group(1)), int(match.group(2)))
            break
    if not closing_time:
        match = re.search(r"(?i)(?:son başvuru|başvuru)[^\n]{0,100}?(?:saat\s*)?([01]?\d|2[0-3])[:.]([0-5]\d)", job_source_text(job))
        if match:
            closing_time = (int(match.group(1)), int(match.group(2)))
    if closing_time:
        now = datetime.now(ZoneInfo("Europe/Istanbul"))
        return (now.hour, now.minute) <= closing_time
    return True

def job_editorial_text(job):
    article = job.get("editorial_article") or {}
    if isinstance(article, str):
        try:
            article = json.loads(article)
        except (TypeError, ValueError):
            article = {}
    parts = []
    if isinstance(article, dict):
        intro = str(article.get("intro") or "").strip()
        if intro:
            parts.append(intro)
        for section in article.get("sections") or []:
            if not isinstance(section, dict):
                continue
            heading = str(section.get("heading") or "").strip()
            if heading:
                parts.append(heading)
            paragraphs_list = section.get("paragraphs") or []
            if isinstance(paragraphs_list, str):
                paragraphs_list = [paragraphs_list]
            parts.extend(str(value).strip() for value in paragraphs_list if str(value).strip())
    if parts:
        return "\n".join(parts).strip()
    return str(job.get("editorial_content") or job.get("editorial_summary") or "").strip()


def job_indexable(job):
    # Only substantial, listing-specific editorial articles qualify for indexing.
    editorial = job_editorial_text(job)
    return (
        job_is_live(job)
        and len(editorial) >= 400
        and bool(safe_http_url(job.get("source_url")))
        and bool(job.get("institution"))
        and bool(job.get("title"))
    )

def job_posting_schema(job, title, description, institution, path, deadline):
    # Google JobPosting is emitted only for a substantive individual job page with a real posting date.
    posted = parsed_date(job.get("announcement_start_date"))
    city = str(job.get("city") or "").strip()
    # Avoid emitting a JobPosting rich-result payload when a required real-world
    # workplace location is missing or the source only says "Türkiye geneli".
    if not posted or not job_indexable(job) or not city or fold(city) in ("turkiye geneli", "turkiye", "genel"):
        return None
    data = {
        "@context": "https://schema.org",
        "@type": "JobPosting",
        "title": title,
        "description": paragraphs(description),
        "datePosted": posted.isoformat(),
        "hiringOrganization": {"@type": "Organization", "name": institution},
        "url": BASE + path,
        "identifier": {"@type": "PropertyValue", "name": "KamuPusula ilan numarası", "value": str(job.get("id"))}
    }
    end_date = parsed_date(deadline)
    if end_date:
        data["validThrough"] = end_date.isoformat() + "T23:59:59+03:00"
    data["jobLocation"] = {"@type": "Place", "address": {"@type": "PostalAddress", "addressLocality": city, "addressCountry": "TR"}}
    return data

def institution_logo_host(job):
    """Resolve only institution-owned HTTPS domains; use their site favicon as a compact logo."""
    candidates = []
    for entry in job.get("source_links") or []:
        if isinstance(entry, dict):
            candidates.append(entry.get("source_url"))
    candidates.append(job.get("source_url"))
    for value in candidates:
        raw = safe_http_url(value)
        if not raw or not job_source_is_official(raw):
            continue
        host = (urlparse(raw).hostname or "").lower().removeprefix("www.")
        if host:
            return host
    name = fold(job.get("institution") or "")
    known = (
        (("tarim ve orman", "doga koruma ve milli parklar", "dkmp"), "tarimorman.gov.tr"),
        (("sosyal guvenlik kurumu", "sgk"), "sgk.gov.tr"),
        (("rekabet kurumu",), "rekabet.gov.tr"),
        (("savunma sanayii baskanligi",), "ssb.gov.tr"),
        (("karayollari genel mudurlugu", "kgm"), "kgm.gov.tr"),
        (("icisleri bakanligi",), "icisleri.gov.tr"),
        (("saglik bakanligi",), "saglik.gov.tr"),
        (("milli egitim bakanligi",), "meb.gov.tr"),
        (("iskur", "turkiye is kurumu"), "iskur.gov.tr"),
        (("osym", "olcme secme yerlestirme merkezi"), "osym.gov.tr"),
        (("adalet bakanligi",), "adalet.gov.tr"),
        (("hazine ve maliye",), "hmb.gov.tr"),
        (("cevre sehircilik",), "csb.gov.tr"),
        (("enerji ve tabii kaynaklar",), "enerji.gov.tr"),
        (("ticaret bakanligi",), "ticaret.gov.tr"),
        (("kultur ve turizm",), "ktb.gov.tr"),
        (("genclik ve spor",), "gsb.gov.tr"),
        (("tarim kredi",), "tarimkredi.org.tr"),
    )
    for needles, host in known:
        if any(needle in name for needle in needles):
            return host
    return None


def institution_logo_url(job):
    host = institution_logo_host(job)
    return ("https://www.google.com/s2/favicons?domain=" + host + "&sz=96") if host else ""


def institution_monogram(value):
    words = [part for part in re.split(r"[^A-Za-zÇĞİÖŞÜçğıöşü0-9]+", str(value or "").strip()) if part]
    if not words:
        return "KP"
    return "".join(word[0] for word in words[:2]).upper()


def job_card(job):
    title_raw = clean_job_title(job.get("title"))
    title = esc(title_raw)
    institution_raw = job_institution_label(job)
    institution = esc(institution_raw)
    logo_url = esc(institution_logo_url(job))
    logo_html = f'<img src="{logo_url}" alt="" loading="lazy" decoding="async" referrerpolicy="no-referrer">' if logo_url else ""
    institution_mark = f'<span class="institution-mark" aria-hidden="true">{logo_html}<b>{esc(institution_monogram(institution_raw))}</b></span>'
    city_raw = job_city_label(job)
    city = esc(city_raw if city_raw not in ("Belirtilmemiş", "İlanda belirtilmemiş") else "Konum kaynakta belirtilmemiş")
    kind_raw = str(job.get("recruitment_type") or "").strip()
    if not kind_raw or len(kind_raw) > 55 or re.search(r"(?i)edilecektir|yapılacaktır|20\d{2}", kind_raw): kind_raw = "Personel alımı"
    kind = esc(kind_raw)
    institution_type_raw = job_institution_type(job)
    institution_type = esc(institution_type_raw)
    deadline = job.get("application_end_date") or job.get("deadline")
    published_for_card = job_publication_date(job)
    posted = relative_date_label(published_for_card.isoformat()) if published_for_card else ""
    education_raw = job_education(job)
    education_label = education_raw if education_raw not in ("İlanda belirtilmemiş", "Belirtilmemiş") else "Belirtilmemiş"
    kpss_raw = job_kpss_label(job)
    kpss_min_raw = job_kpss_min_score(job)
    age_raw = job_age_limit(job)
    residency_raw = job_residency(job)
    department_raw = job_department_label(job)
    application_period = job_application_period(job)
    condition_badges = "".join('<span class="decision-badge"><b>'+esc(label)+'</b> '+esc(value)+'</span>' for label, value in (("KPSS", kpss_raw), ("Asgari KPSS", kpss_min_raw), ("Eğitim", education_label), ("Başvuru", application_period), ("İkamet", residency_raw), ("Yaş", age_raw)) if value and value not in ("Belirtilmemiş", "İlanda belirtilmemiş", "Tarih belirtilmemiş"))
    rules = job_rule_data(job)
    kpss_year = str(rules.get("kpss_year") or "").strip()
    license_values = rules.get("driving_license") or []
    license_label = ", ".join(map(str, license_values)) if isinstance(license_values, list) else str(license_values or "")
    gender_label = str(rules.get("gender") or "").strip()
    extra_badges = "".join(
        '<span class="decision-badge"><b>'+label+'</b> '+esc(value)+'</span>'
        for label, value in (("KPSS yılı", kpss_year), ("Ehliyet", license_label), ("Cinsiyet", gender_label))
        if value
    )
    education_filter = esc(job_education_filter(job))
    kpss_filter = esc(fold(kpss_raw))
    kpss_min_match = re.search(r"\d+(?:[,.]\d+)?", kpss_min_raw) if kpss_min_raw.startswith("En az") else None
    kpss_min_filter = str(float(kpss_min_match.group(0).replace(",", "."))) if kpss_min_match else ""
    vacancy_value = job.get("vacancy_count")
    vacancy = esc(job_vacancy_label(job))
    vacancy_html = f'<span>Kontenjan: {vacancy}</span>' if vacancy_value not in (None, "") else ""
    checked = timestamp_label(job.get("last_checked_at"))
    url = detail_url(job)
    source = safe_http_url(job.get("source_url"))
    pdf = safe_http_url(job.get("pdf_url"))
    source_icon = '<svg viewBox="0 0 24 24" aria-hidden="true" focusable="false"><path d="M14 4h6v6M20 4 10 14M18 13v6a1 1 0 0 1-1 1H5a1 1 0 0 1-1-1V7a1 1 0 0 1 1-1h6" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/></svg>'
    # Prefer an exact official URL fetched and verified by the AI enrichment crawler.
    source_entries = []
    for entry in job.get("source_links") or []:
        if isinstance(entry, dict) and job_source_is_official(entry.get("source_url")):
            source_entries.append(entry)
    if source:
        source_entries.append({"source_url": source, "source_name": job.get("source_name") or "Kaynak"})
    unique_sources = []
    seen_source_urls = set()
    for entry in source_entries:
        safe_url = safe_http_url(entry.get("source_url"))
        if safe_url and safe_url not in seen_source_urls:
            seen_source_urls.add(safe_url)
            unique_sources.append((safe_url, str(entry.get("source_name") or "Kaynak")))
    if unique_sources:
        source_label = unique_sources[0][1]
        source_host = (urlparse(unique_sources[0][0]).hostname or "").lower()
        secondary_source = source_host.endswith("memurobotu.com") or "ikincil" in fold(source_label)
        source_action = "Kaynak sayfasını aç" if secondary_source else ("Resmî ilanı aç" if job_source_is_official(unique_sources[0][0]) else ("İlan PDF'ini aç" if "pdf" in fold(source_label) else "İlana git"))
        source_html = f'<a class="source-mini" href="{esc(unique_sources[0][0])}" target="_blank" rel="noopener noreferrer">{source_icon} {esc(source_action)}</a>'

    else:
        source_html = '<span class="source-mini muted">Kaynak bağlantısı bulunamadı</span>'
    company_note = '<p class="company-note">Şirket tüzel kişiliği: kamu kurumu kadrosu ve işveren statüsünü resmî ilandan doğrulayın.</p>' if institution_type_raw == "Şirket tüzel kişiliği" else ""
    posted_date = published_for_card
    posted_html = f'<span class="posted-date">Yayın: {esc(posted)}</span>' if posted else ""
    institution_type_html = f'<span class="institution-type-label">{institution_type}</span>' if institution_type_raw and fold(institution_type_raw) not in ("kurum türü belirtilmemiş", "belirtilmemiş") else ""
    deadline_date = parsed_date(deadline)
    whatsapp_svg = '<svg viewBox="0 0 24 24" aria-hidden="true" focusable="false"><path fill="currentColor" d="M20.5 3.5A11.8 11.8 0 0 0 12.1 0C5.6 0 .3 5.3.3 11.8c0 2.1.5 4.1 1.6 5.9L.2 24l6.4-1.7a11.8 11.8 0 0 0 5.5 1.4h.1c6.5 0 11.8-5.3 11.8-11.8 0-3.2-1.2-6.2-3.5-8.4ZM12.1 21.7a9.8 9.8 0 0 1-5-1.4l-.4-.2-3.8 1 1-3.7-.2-.4a9.8 9.8 0 0 1-1.5-5.2c0-5.4 4.4-9.8 9.9-9.8a9.8 9.8 0 0 1 7 2.9 9.8 9.8 0 0 1 2.9 7c0 5.4-4.5 9.8-9.9 9.8Zm5.4-7.4c-.3-.1-1.8-.9-2-.9-.3-.1-.5-.2-.7.1-.2.3-.8 1-1 1.2-.1.2-.3.2-.6.1-.3-.2-1.3-.5-2.4-1.5-.9-.8-1.5-1.8-1.7-2.1-.2-.3 0-.5.1-.6l.5-.5c.1-.2.2-.3.3-.5.1-.2 0-.4 0-.5-.1-.2-.7-1.7-.9-2.2-.2-.6-.5-.5-.7-.5h-.6c-.2 0-.5.1-.8.4-.3.3-1 1-1 2.5s1.1 2.9 1.2 3.1c.2.2 2.1 3.2 5.1 4.5.7.3 1.3.5 1.7.6.7.2 1.4.2 1.9.1.6-.1 1.8-.7 2-1.4.3-.7.3-1.3.2-1.4-.1-.1-.3-.2-.6-.4Z"/></svg>'
    star_svg = '<svg viewBox="0 0 24 24" aria-hidden="true" focusable="false"><path d="m12 2.7 2.85 5.78 6.38.93-4.62 4.5 1.09 6.35L12 17.26l-5.7 3 1.09-6.35-4.62-4.5 6.38-.93L12 2.7Z" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round"/></svg>'
    pin_svg = '<svg viewBox="0 0 24 24" aria-hidden="true" focusable="false"><path d="M20 10c0 5-8 12-8 12S4 15 4 10a8 8 0 1 1 16 0Z" fill="none" stroke="currentColor" stroke-width="1.8"/><circle cx="12" cy="10" r="2.5" fill="none" stroke="currentColor" stroke-width="1.8"/></svg>'
    city_html = f'<span>{pin_svg} {esc(city_raw)}</span>' if city_raw not in ("Belirtilmemiş", "İlanda belirtilmemiş") else ""
    check_svg = '<svg viewBox="0 0 24 24" aria-hidden="true" focusable="false"><path d="m5 12 4 4L19 6" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/></svg>'
    search_text = " ".join(str(value or "") for value in (title_raw, institution_raw, job.get("description"), job.get("ai_readable_content"), job.get("requirements"), job.get("city"), job.get("recruitment_type"), institution_type_raw, job.get("positions") or "", education_raw, kpss_raw, age_raw, residency_raw))
    search_index = esc(fold(search_text)[:12000])
    kpss_class = "known" if kpss_raw != "Belirtilmemiş" else "unknown"
    return f'''<article class="job-card" data-job data-id="{esc(job.get("id"))}" data-search="{search_index}" data-city="{esc(fold(city_raw))}" data-kind="{esc(fold(kind))}" data-education="{education_filter}" data-kpss="{kpss_filter}" data-kpss-min="{kpss_min_filter}" data-deadline="{esc(deadline_date.isoformat() if deadline_date else "")}" data-posted="{esc(posted_date.isoformat() if posted_date else "")}" data-vacancy="{esc(job.get("vacancy_count") if job.get("vacancy_count") is not None else "")}" data-residency="{esc(fold(residency_raw))}">
      <div class="job-card-top"><span class="pill">{kind}</span>{posted_html}</div>
      <h3><a href="{url}">{title}</a></h3>
      <div class="institution-brand">{institution_mark}<div class="institution" title="{institution}">{institution}</div></div>
      <div class="institution-kind">{institution_type_html}<span class="source-trust">{esc(job_source_label(job))}</span></div>
      {company_note}
      <div class="job-meta">{city_html}{vacancy_html}</div>
      <div class="decision-badges" aria-label="Kaynakta belirtilen başvuru koşulları">{condition_badges}{extra_badges}
      </div>
      <div class="job-card-bottom"><div><strong class="deadline">{esc("Son başvuru: "+date_label(deadline) if deadline else "Son başvuru tarihi belirtilmemiş")}</strong><div>{deadline_badge(deadline)}</div></div><div class="job-actions"><button type="button" class="icon-action favorite-action" data-favorite="{esc(job.get("id"))}" aria-label="Favorilere ekle" title="Favorilere ekle">{star_svg}<span>Kaydet</span></button><button type="button" class="share-action" data-share-title="{title}" data-share-url="{esc(BASE+url)}" title="WhatsApp'ta paylaş">{whatsapp_svg}<span>WhatsApp'ta paylaş</span></button><button type="button" class="compare-action" data-compare="{esc(job.get("id"))}" aria-pressed="false">Karşılaştır</button><a class="text-link" href="{url}">İlan detayları <span aria-hidden="true">→</span></a>{source_html}</div></div>

    </article>'''



def nav(active=""):
    links = [
        ("İlanlar","/ilanlar/","ilanlar"),
        ("Haberler","/haberler/","haberler"),
        ("Tercih Robotu","/tercih-robotu/","tercih"),
        ("Kurumlar","/kurumlar/","kurumlar"),
        ("KPSS Rehberi","/kpss-rehberi/","rehber"),
        ("İlan doğrulama","/ilan-dogrulama/","dogrulama"),
        ("SSS","/sss/","sss"),
        ("Hakkımızda","/hakkimizda/","hakkimizda"),
        ("İletişim","/iletisim/","iletisim"),
    ]
    def link(label, url, key):
        return f'<a class="nav-link {"active" if key==active else ""}" href="{url}">{label}</a>'
    all_links = "".join(link(*item) for item in links)
    return f'''<header class="site-header"><div class="container nav-wrap">
      <a class="brand" href="/" aria-label="KamuPusula ana sayfa"><span class="brand-mark">K</span><span>KamuPusula<small>KAMU İLANLARI PLATFORMU</small></span></a>
      <nav class="desktop-nav" aria-label="Ana menü">{all_links}</nav>
      <div class="site-tools"><button type="button" data-theme-toggle aria-label="Tema görünümünü değiştir">Tema</button><button type="button" data-font="smaller" aria-label="Yazıyı küçült">A−</button><button type="button" data-font="larger" aria-label="Yazıyı büyüt">A+</button></div>
      <button class="menu-toggle" aria-label="Menüyü aç" aria-expanded="false" type="button" onclick="document.body.classList.toggle('menu-open');this.setAttribute('aria-expanded',document.body.classList.contains('menu-open'))">{icon_svg("menu")}</button>
    </div><nav class="mobile-nav container" aria-label="Mobil menü">{all_links}</nav></header>'''
def mobile_quick_nav(active=""):
    links = [
        ("Keşfet", "/ilanlar/", "ilanlar", "search"),
        ("Tercih", "/tercih-robotu/", "tercih", "compass"),
        ("Kaydedilen", "/ilanlar/?favorites=1", "favoriler", "check"),
        ("Kurumlar", "/kurumlar/", "kurumlar", "building"),
    ]
    items = ""
    for label, url, key, icon in links:
        current = ' aria-current="page"' if key == active else ""
        selected = " active" if key == active else ""
        items += f'<a class="mobile-quick-link{selected}" href="{url}"{current}><span class="mobile-quick-icon">{icon_svg(icon)}</span><span>{label}</span></a>'
    return f'<nav class="mobile-quick-nav" aria-label="Hızlı gezinme">{items}</nav>'


def footer():
    return f'''<footer class="site-footer"><div class="container footer-grid">
      <div class="footer-brand"><a class="brand brand-light" href="/"><span class="brand-mark">K</span><span>KamuPusula<small>BAĞIMSIZ İLAN TAKİP PLATFORMU</small></span></a><p><strong>KamuPusula bağımsız bir bilgilendirme ve ilan takip platformudur. Herhangi bir devlet kurumunu temsil etmez; resmî devlet hizmeti sunmaz ve başvuru kabul etmez.</strong> İlan bilgileri keşif amacıyla sunulur. Başvuru şartları, tarihler ve güncellik için ilgili kurumun kendi resmî duyurusunu esas alın.</p><p>Resmî kaynaklar: <a href="https://kariyerkapisi.gov.tr/isealim" target="_blank" rel="noopener noreferrer">Kariyer Kapısı</a> · <a href="https://www.osym.gov.tr/" target="_blank" rel="noopener noreferrer">ÖSYM</a> · İlgili kamu kurumunun resmî internet sitesi.</p></div>
      <div><h3>Keşfet</h3><a href="/ilanlar/">Güncel ilanlar</a><a href="/rehber-merkezi/">Aday rehber merkezi</a><a href="/kpss-rehberi/">KPSS rehberi</a><a href="/kpss-p3-lisans/">KPSS P3 lisans</a><a href="/kpss-p93-onlisans/">KPSS P93 ön lisans</a><a href="/kpss-p94-lise/">KPSS P94 lise</a><a href="/kpss-nitelik-kodu-okuma/">Nitelik kodları rehberi</a><a href="/kariyer-kapisi-basvuru-rehberi/">Kariyer Kapısı başvuru rehberi</a><a href="/sozlesmeli-personel-alimi/">Sözleşmeli personel alımı</a><a href="/belediye-personel-alimi/">Belediye personel alımı</a><a href="/ilan-dogrulama/">İlanlar nasıl doğrulanır?</a><a href="/sss/">Sık sorulan sorular</a></div>
      <div><h3>KamuPusula</h3><a href="/hakkimizda/">Hakkımızda</a><a href="/iletisim/">İletişim</a><a href="/kullanim-kosullari/">Kullanım koşulları</a><a href="/site-haritasi/">Site haritası</a><a href="{PRIVACY_URL}">Gizlilik politikası</a></div>
      <div><h3>Önemli bilgi</h3><p>KamuPusula resmî kurum veya işe alım mercii değildir. İlan koşulları, tarihler ve başvuru işlemlerinde yalnızca ilgili kurumun güncel duyurusu geçerlidir.</p></div>
    </div><div class="container footer-bottom"><span>© {datetime.now().year} KamuPusula</span><span>Bağımsız kamu ilanı bilgilendirme platformu</span></div></footer>'''

CSS = r"""
:root{--navy:#102443;--blue:#2155b5;--blue2:#3477e6;--cyan:#dceaff;--ink:#17243a;--muted:#68778d;--bg:#f5f7fb;--line:#e5eaf2;--white:#fff;--green:#117d58;--gold:#a76814;--shadow:0 14px 40px rgba(22,44,82,.08);--radius:18px}
*{box-sizing:border-box}html{scroll-behavior:smooth}body{margin:0;background:var(--bg);color:var(--ink);font-family:Inter,ui-sans-serif,system-ui,-apple-system,"Segoe UI",sans-serif;line-height:1.65}a{color:inherit;text-decoration:none}a:hover{color:var(--blue)}button,input,select{font:inherit}.container{width:min(1160px,calc(100% - 40px));margin:auto}
.site-header{background:#fff;border-bottom:1px solid var(--line);position:sticky;top:0;z-index:20}.nav-wrap{height:78px;display:flex;align-items:center;justify-content:space-between;gap:26px}.brand{display:flex;align-items:center;gap:11px;font-size:20px;font-weight:900;letter-spacing:-.7px;line-height:1.1}.brand small{display:block;font-size:8px;letter-spacing:1.4px;color:#7b8799;margin-top:5px;font-weight:800}.brand-mark{width:43px;height:43px;display:grid;place-items:center;border-radius:13px;background:linear-gradient(145deg,#143b83,#3577e6);color:white;font-size:24px;font-weight:950;box-shadow:0 7px 18px #2155b533}.desktop-nav{display:flex;align-items:center;gap:clamp(9px,1.1vw,15px);white-space:nowrap;flex-shrink:0}.nav-link{font-size:12px;font-weight:750;color:#53627a;letter-spacing:-.1px;line-height:1.2;transition:color .15s}.nav-link.active,.nav-link:hover{color:var(--blue)}.nav-more{position:relative}.nav-more summary{list-style:none;cursor:pointer;display:flex;align-items:center;gap:5px;font-size:12px;font-weight:800;color:#53627a;line-height:1.2}.nav-more summary::-webkit-details-marker{display:none}.nav-more[open] summary,.nav-more summary:hover{color:var(--blue)}.nav-more-menu{position:absolute;top:calc(100% + 17px);right:0;min-width:190px;padding:8px;background:#fff;border:1px solid var(--line);border-radius:12px;box-shadow:0 14px 34px #17243a20;display:grid;gap:2px}.nav-more-menu .nav-link{padding:10px 11px;border-radius:8px}.nav-more-menu .nav-link:hover,.nav-more-menu .nav-link.active{background:#f1f5fc}.site-tools{display:flex;align-items:center;gap:5px;flex-shrink:0}.site-tools button{border:1px solid var(--line);background:#fff;color:#52627a;border-radius:8px;padding:7px 9px;font-size:11px;font-weight:800;line-height:1;cursor:pointer}.site-tools button:hover{border-color:#b8ccef;color:var(--blue)}.nav-button,.button-primary{display:inline-flex;align-items:center;justify-content:center;gap:9px;padding:12px 17px;border-radius:11px;background:var(--blue);color:#fff;font-size:13px;font-weight:800;box-shadow:0 7px 18px #2155b526}.nav-button:hover,.button-primary:hover{color:#fff;background:#17428f}.menu-toggle,.mobile-nav{display:none}
.hero{background:radial-gradient(ellipse at 85% 15%,#3b76d7 0,transparent 30%),linear-gradient(115deg,#0d2345 0%,#173e82 58%,#235dbb 100%);color:#fff;padding:76px 0 88px;position:relative;overflow:hidden}.hero:after{content:"";position:absolute;width:440px;height:440px;border:1px solid #ffffff18;border-radius:50%;right:-100px;bottom:-310px;box-shadow:0 0 0 45px #ffffff08,0 0 0 90px #ffffff05}.hero-grid{display:grid;grid-template-columns:1.25fr .75fr;gap:55px;align-items:center;position:relative;z-index:1}.eyebrow{display:inline-flex;align-items:center;gap:9px;border:1px solid #ffffff40;background:#ffffff12;border-radius:40px;padding:7px 12px;font-size:10px;font-weight:850;letter-spacing:1.1px;color:#dbe8ff}.pulse{width:7px;height:7px;background:#6fe0b0;border-radius:50%;box-shadow:0 0 0 5px #6fe0b025}.hero h1{font-size:clamp(38px,5vw,61px);line-height:1.06;letter-spacing:-2.5px;margin:21px 0 17px;max-width:720px}.hero p{font-size:16px;line-height:1.8;color:#dbe6f8;max-width:620px;margin:0 0 27px}.search-panel{max-width:690px;background:white;border-radius:15px;padding:7px;display:flex;gap:8px;box-shadow:0 18px 42px #071b3e55}.search-panel input{flex:1;min-width:0;border:0;outline:0;padding:12px 14px;color:var(--ink);font-size:14px}.search-panel button{border:0;border-radius:10px;background:#1c55b7;color:white;padding:0 22px;font-weight:850;cursor:pointer}.hero-note{font-size:11px;color:#b8c9e4;margin-top:13px}.hero-visual{justify-self:end;width:min(100%,370px);background:linear-gradient(150deg,#ffffff1c,#ffffff09);border:1px solid #ffffff35;border-radius:24px;padding:23px;box-shadow:0 25px 60px #071b3e35;backdrop-filter:blur(10px)}.hero-visual-head{display:flex;align-items:center;justify-content:space-between;color:#d8e7ff;font-size:11px;font-weight:800}.live-dot{width:8px;height:8px;background:#65d6a5;border-radius:50%;display:inline-block;margin-right:6px}.hero-count{font-size:47px;font-weight:900;line-height:1.2;margin:20px 0 0}.hero-count-label{color:#d4e2f8;font-size:13px}.hero-mini-list{margin-top:23px;border-top:1px solid #ffffff30;padding-top:15px;display:grid;gap:13px}.hero-mini-row{display:flex;align-items:center;gap:11px;font-size:12px;color:#e7effd}.mini-icon{width:29px;height:29px;display:grid;place-items:center;border-radius:9px;background:#ffffff17}
.stats-wrap{margin-top:-36px;position:relative;z-index:2}.stats{display:grid;grid-template-columns:repeat(4,1fr);gap:13px}.stat{background:white;border:1px solid var(--line);border-radius:15px;padding:18px 20px;box-shadow:var(--shadow)}.stat strong{display:block;font-size:25px;color:var(--blue);line-height:1.25}.stat span{font-size:10px;letter-spacing:.8px;color:var(--muted);font-weight:850}
main{padding:38px 0 75px}.section{margin-top:52px}.section:first-child{margin-top:0}.section-heading{display:flex;align-items:end;justify-content:space-between;gap:20px;margin-bottom:19px}.section-heading h2{margin:0;font-size:25px;line-height:1.2;letter-spacing:-.7px}.section-heading p{margin:7px 0 0;color:var(--muted);font-size:13px}.section-link{font-size:12px;font-weight:850;color:var(--blue);white-space:nowrap}.job-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:14px}.job-card{background:#fff;border:1px solid var(--line);border-radius:16px;padding:19px 20px;transition:transform .18s,box-shadow .18s,border-color .18s}.job-card:hover{transform:translateY(-2px);box-shadow:var(--shadow);border-color:#cbd9f0}.job-card-top{display:flex;justify-content:space-between;align-items:center;gap:12px}.pill{display:inline-flex;background:#edf3ff;color:#1d54b3;padding:5px 9px;border-radius:7px;font-size:10px;font-weight:850}.small{font-size:10px}.muted{color:var(--muted)}.job-card h3{font-size:16px;line-height:1.4;letter-spacing:-.2px;margin:13px 0 5px}.institution-brand{display:flex;align-items:center;gap:9px;min-width:0;margin-top:12px}.institution-mark{width:34px;height:34px;flex:0 0 34px;border:1px solid var(--line);border-radius:9px;background:#f7f9fd;display:grid;place-items:center;position:relative;overflow:hidden;color:var(--blue);font-size:10px;font-weight:900}.institution-mark img{position:absolute;inset:0;width:100%;height:100%;object-fit:contain;padding:3px;background:#fff}.institution-mark b{font-size:10px}.institution-brand .institution{min-width:0}.institution{font-size:12px;color:#53647b;font-weight:700}.job-meta{display:flex;flex-wrap:wrap;gap:8px;margin-top:13px}.job-meta span{font-size:10px;background:#f3f6fa;color:#5e6e83;border-radius:7px;padding:5px 8px}.job-card-bottom{border-top:1px solid var(--line);margin-top:15px;padding-top:13px;display:flex;justify-content:space-between;gap:10px;align-items:center}.posted-date{font-size:10px;color:var(--muted);font-weight:750}.institution{max-width:100%;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}.institution-kind{display:flex;flex-wrap:wrap;gap:8px;margin-top:6px;font-size:10px;color:#52647d}.verified-mark{color:#117d58;font-weight:800}.company-note{font-size:10px;color:#9a5a12;background:#fff7e8;border-radius:7px;padding:6px 8px;margin:8px 0 0}.deadline-badge{display:inline-flex;margin-top:5px;padding:4px 7px;border-radius:6px;background:#eaf7f0;color:#117d58;font-size:10px;font-weight:850}.deadline-badge.urgent{background:#fff0e9;color:#b33c18}.deadline-badge.neutral{background:#f0f2f5;color:#68778d}.last-checked{display:block;color:#7b8799;font-size:9px;margin-top:5px}.job-actions{display:flex;align-items:center;gap:8px;flex-wrap:wrap;justify-content:flex-end}.icon-action{border:1px solid var(--line);background:#fff;border-radius:8px;padding:6px 9px;color:var(--blue);font-size:15px;cursor:pointer}.icon-action.is-saved{background:#fff5d9;border-color:#f2d27b;color:#9a6500}.job-source-row{margin-top:9px}.source-mini{font-size:10px;font-weight:850;color:var(--blue)}.listing-filters .filter-row{grid-template-columns:1.2fr 1fr 1fr 1fr 1fr auto}.filter-extra{display:flex;flex-wrap:wrap;gap:9px;align-items:center}.filter-extra select,.filter-extra button{border:1px solid var(--line);border-radius:9px;padding:9px 11px;background:#fff;color:var(--ink);font-size:12px}.filter-extra button{cursor:pointer}.filter-extra .alert-button{background:#fff8e8;border-color:#f0d9a7;color:#81520b;font-weight:800}.empty-actions{display:flex;justify-content:center;gap:10px;flex-wrap:wrap;margin-top:13px}.institution-row{display:flex;justify-content:space-between;gap:12px;padding:10px 0;border-bottom:1px solid var(--line);font-size:12px}.institution-row span:first-child{overflow:hidden;text-overflow:ellipsis;white-space:nowrap}.calculator-grid{display:grid;grid-template-columns:repeat(4,1fr);gap:10px}.calculator-grid label{display:grid;gap:5px;font-size:11px;color:var(--muted)}.calculator-grid input{width:100%;padding:10px;border:1px solid var(--line);border-radius:8px}.calc-result{font-size:24px;font-weight:900;color:var(--blue);margin-top:12px}.deadline{font-size:10px;color:var(--gold);font-weight:800}.text-link{font-size:11px;color:var(--blue);font-weight:850;white-space:nowrap}
.widget-grid{display:grid;grid-template-columns:1fr 1fr 1fr;gap:14px}.widget{background:white;border:1px solid var(--line);border-radius:16px;padding:20px}.widget-kicker{font-size:10px;letter-spacing:.9px;text-transform:uppercase;color:var(--muted);font-weight:850}.widget h3{font-size:17px;margin:7px 0 12px}.chip-list{display:flex;flex-wrap:wrap;gap:8px}.chip{display:inline-flex;padding:7px 10px;border-radius:9px;background:#f0f4fa;color:#38506f;font-size:11px;font-weight:750}.chip:hover{background:#e5efff;color:var(--blue)}
.tag-cloud-widget{overflow:hidden}.tag-cloud{display:flex;flex-wrap:wrap;align-items:center;gap:8px}.tag-cloud-link{display:inline-flex;align-items:center;padding:7px 10px;border:1px solid #e2e9f3;border-radius:999px;background:#f7f9fc;color:#365477;font-weight:750;line-height:1.25;text-decoration:none;transition:background .15s,border-color .15s,color .15s}.tag-cloud-link:hover{background:#eaf1ff;border-color:#c9d9f5;color:var(--blue)}.tag-size-1{font-size:13px}.tag-size-2{font-size:12px}.tag-size-3{font-size:11px}.tag-cloud-note{margin:13px 0 0;color:var(--muted);font-size:10px;line-height:1.5}
.feature-grid{display:grid;grid-template-columns:repeat(3,1fr);gap:14px}.feature{background:white;border:1px solid var(--line);border-radius:16px;padding:21px}.feature-icon{width:39px;height:39px;border-radius:12px;background:#edf3ff;color:var(--blue);display:grid;place-items:center;font-weight:900;font-size:17px}.feature h3{font-size:15px;margin:13px 0 6px}.feature p{font-size:12px;color:var(--muted);margin:0}
.cta-band{margin-top:54px;background:linear-gradient(115deg,#102c5e,#1f58b2);border-radius:20px;padding:28px 31px;color:white;display:flex;justify-content:space-between;align-items:center;gap:22px}.cta-band h2{font-size:22px;margin:0 0 6px}.cta-band p{font-size:12px;color:#d4e2f8;margin:0}.cta-band .button-light{background:white;color:#17458f;border-radius:10px;padding:12px 16px;font-size:12px;font-weight:850;white-space:nowrap}
.page-hero{background:linear-gradient(115deg,#102443,#1d4e9f);color:#fff;padding:45px 0 48px}.breadcrumbs{font-size:11px;color:#d3e1f6;margin-bottom:14px}.breadcrumbs a{color:#fff}.page-hero h1{font-size:clamp(30px,4vw,43px);line-height:1.15;letter-spacing:-1.3px;margin:0 0 10px}.page-hero p{max-width:760px;color:#d9e5f7;font-size:14px;margin:0}.content-layout{display:grid;grid-template-columns:minmax(0,1fr) 290px;gap:26px;align-items:start}.prose,.detail-panel,.side-card{background:white;border:1px solid var(--line);border-radius:16px;padding:25px;box-shadow:0 5px 20px #19365d06}.prose h2{font-size:20px;line-height:1.3;margin:28px 0 9px}.prose h2:first-child{margin-top:0}.prose h3{font-size:16px;margin:22px 0 8px}.prose p,.prose li{font-size:13px;color:#4c5d73;line-height:1.85}.prose ul{padding-left:20px}.prose a{color:var(--blue);text-decoration:underline}.side-stack{display:grid;gap:13px}.side-card h3{font-size:14px;margin:0 0 11px}.side-card p{font-size:12px;color:var(--muted);margin:0 0 13px}.side-card .button-primary{width:100%;text-align:center}.side-links{display:grid;gap:9px}.side-links a{font-size:12px;color:#435875;font-weight:700}
.listing-page-grid{display:grid;grid-template-columns:minmax(0,1fr) 290px;gap:24px}.listing-filters{background:white;border:1px solid var(--line);border-radius:15px;padding:15px;display:grid;gap:10px;margin-bottom:15px}.filter-row{display:grid;grid-template-columns:1.4fr 1fr 1fr auto;gap:9px}.filter-row input,.filter-row select{min-width:0;width:100%;border:1px solid var(--line);border-radius:9px;padding:10px 11px;font-size:12px;background:#fff;color:var(--ink)}.filter-row button{border:0;border-radius:9px;background:var(--blue);color:white;font-size:12px;font-weight:800;padding:0 17px;cursor:pointer}.results-label{font-size:11px;color:var(--muted);margin:0 0 12px}
.detail-topline{display:flex;align-items:center;justify-content:space-between;gap:12px;margin-bottom:14px}.detail-title{font-size:clamp(26px,4vw,38px);line-height:1.2;letter-spacing:-1px;margin:0 0 10px}.detail-institution{font-size:15px;font-weight:750;color:#53647b}.detail-facts{display:grid;grid-template-columns:repeat(3,1fr);gap:10px;margin:23px 0}.fact{background:#f4f7fb;border-radius:11px;padding:13px}.fact span{display:block;font-size:9px;color:var(--muted);letter-spacing:.7px;font-weight:850;text-transform:uppercase}.fact strong{display:block;font-size:12px;margin-top:5px}.detail-panel h2{font-size:18px;margin:25px 0 10px}.detail-panel p{font-size:13px;line-height:1.85;color:#4d5d72}.detail-panel ul{font-size:13px;color:#4d5d72;padding-left:19px}.source-box{border:1px solid #d9e5f6;background:#f3f7ff;border-radius:12px;padding:15px;margin-top:20px}.source-box strong{font-size:13px}.source-box p{font-size:11px;margin:4px 0 12px}
.faq-list{display:grid;gap:10px}.faq-item{background:white;border:1px solid var(--line);border-radius:13px;padding:16px 18px}.faq-item summary{cursor:pointer;font-size:13px;font-weight:850}.faq-item p{font-size:12px;color:var(--muted);line-height:1.8;margin:10px 0 0}
.notice{border-left:3px solid #d79b39;background:#fff9ee;padding:14px 16px;border-radius:0 10px 10px 0;color:#77551d;font-size:11px;margin-top:18px}
.site-footer{background:#0e1d35;color:#dbe5f4;padding:45px 0 20px}.footer-grid{display:grid;grid-template-columns:1.5fr 1fr 1fr 1.2fr;gap:30px}.brand-light{color:#fff}.brand-light small{color:#a9bad4}.footer-brand p,.footer-grid p{font-size:11px;line-height:1.8;color:#aebbd0;max-width:340px}.footer-grid h3{font-size:12px;color:#fff;margin:0 0 13px}.footer-grid>div:not(:first-child){display:flex;flex-direction:column;align-items:flex-start;gap:9px}.footer-grid a:not(.brand){font-size:11px;color:#bac8dc}.footer-grid a:hover{color:#fff}.footer-bottom{border-top:1px solid #ffffff1c;margin-top:30px;padding-top:16px;display:flex;justify-content:space-between;gap:12px;color:#91a2bc;font-size:10px}
.empty{background:white;border:1px dashed #ccd7e7;border-radius:14px;padding:35px;text-align:center;color:var(--muted);font-size:13px;grid-column:1/-1}.empty strong{display:block;color:var(--ink);margin-bottom:4px}
@media(max-width:1100px){.nav-wrap{gap:12px}.desktop-nav{gap:8px}.nav-link{font-size:10px}.brand{font-size:17px}.brand small{font-size:7px}.site-tools button{padding:7px 6px;font-size:10px}}@media(max-width:900px){.desktop-nav,.site-tools{display:none}.site-tools{gap:3px}.site-tools button{font-size:10px;padding:7px 6px}.hero-grid{gap:25px}.footer-grid{grid-template-columns:1.3fr 1fr 1fr}.footer-grid>div:last-child{display:none}.widget-grid{grid-template-columns:1fr 1fr}.content-layout,.listing-page-grid{grid-template-columns:minmax(0,1fr) 250px}}
@media(max-width:900px){.container{width:min(100% - 30px,600px)}.nav-wrap{height:67px}.desktop-nav,.nav-button{display:none}.menu-toggle{display:block;border:1px solid var(--line);background:#fff;border-radius:9px;padding:8px 11px;color:var(--ink);font-size:17px}.mobile-nav{display:none;padding:0 0 14px;gap:7px;flex-direction:column}.menu-open .mobile-nav{display:flex}.mobile-nav a{padding:9px 11px;border-radius:8px;background:#f4f7fb;font-size:12px;font-weight:750}.hero{padding:48px 0 65px}.hero-grid{grid-template-columns:1fr}.hero-visual{display:none}.hero h1{font-size:41px}.hero p{font-size:14px}.search-panel button{padding:0 14px;font-size:12px}.stats{grid-template-columns:repeat(2,1fr);gap:8px}.stat{padding:14px}.stat strong{font-size:21px}.stat span{font-size:9px}.section-heading{align-items:flex-start;flex-direction:column;gap:8px}.section-heading h2{font-size:22px}.job-grid,.feature-grid,.widget-grid{grid-template-columns:1fr}.job-card{padding:16px}.cta-band{padding:22px;align-items:flex-start;flex-direction:column}.page-hero{padding:34px 0}.content-layout,.listing-page-grid{grid-template-columns:1fr}.side-stack{order:2}.filter-row{grid-template-columns:1fr 1fr}.filter-row input:first-child{grid-column:1/-1}.filter-row button{min-height:41px}.detail-facts{grid-template-columns:1fr 1fr}.detail-panel,.prose,.side-card{padding:19px}.footer-grid{grid-template-columns:1fr 1fr;gap:22px}.footer-brand{grid-column:1/-1}.footer-grid>div:last-child{display:none}.footer-bottom{flex-direction:column}.job-card-bottom{align-items:flex-start;flex-direction:column}}
.ai-summary-panel{margin:22px 0;padding:22px;border:1px solid #d8e5fb;border-radius:16px;background:linear-gradient(145deg,#f5f8ff,#fff)}
.ai-summary-heading{display:flex;flex-wrap:wrap;justify-content:space-between;gap:8px;margin-bottom:10px}
.ai-summary-kicker{font-size:10px;font-weight:900;letter-spacing:1.1px;color:#2457aa}
.ai-summary-source,.source-trust{font-size:10px;font-weight:750;color:#52647d}
.ai-summary-panel h2{margin:4px 0 14px}
.ai-summary-panel p{line-height:1.8}
.ai-summary-note{padding:11px 13px;border-radius:9px;background:#edf3ff;color:#435875;font-size:12px}
.notice-inline-facts{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:10px;margin:12px 0 18px}.notice-inline-fact{display:flex;flex-direction:column;gap:4px;padding:12px 14px;border:1px solid #e2e9f4;border-radius:11px;background:#fff}.notice-inline-fact b{font-size:11px;color:#52647d}.notice-inline-fact span{font-size:13px;font-weight:750;color:#17243a}.ai-summary-body p{margin:10px 0;line-height:1.85}.ai-summary-body h3{margin:20px 0 8px;font-size:16px;color:#173e82}.ai-summary-body ul{padding-left:22px;line-height:1.8}@media(max-width:640px){.notice-inline-facts{grid-template-columns:1fr}}
.original-notice{margin:20px 0;border:1px solid var(--line);border-radius:12px;padding:14px 16px;background:#fbfcfe}
.original-notice summary{cursor:pointer;font-weight:850;color:var(--blue)}
.original-notice[open] summary{margin-bottom:15px}
.source-trust{display:inline-flex;align-items:center;padding:4px 7px;border-radius:6px;background:#f2f5f9}
.job-card{height:100%;display:flex;flex-direction:column}
.job-card-bottom{margin-top:auto}
.decision-badges{display:flex;flex-wrap:wrap;gap:7px}
@media(max-width:640px){.ai-summary-panel{padding:16px}.ai-summary-heading{display:grid}.job-card-bottom{gap:13px}}"""

CSS += """
.news-ticker{display:flex;align-items:center;gap:12px;overflow:hidden;margin:0 0 10px;padding:10px 13px;border-radius:11px;background:linear-gradient(100deg,#102e68,#1d4da0);color:#fff;box-shadow:0 7px 20px rgba(20,59,131,.14)}.news-ticker-tag{flex:none;padding:5px 8px;border-radius:6px;background:#f8d34f;color:#17243b;font-size:10px;font-weight:950;letter-spacing:.5px}.news-ticker-window{min-width:0;flex:1;overflow:hidden;white-space:nowrap}.news-ticker-motion{display:inline-flex;align-items:center;gap:24px;width:max-content;animation:newsTickerMove 68s linear infinite;font-size:12px;font-weight:700}.news-ticker-item{display:inline-flex;align-items:center;gap:7px;color:#fff;text-decoration:none}.news-ticker-item b{color:#f8d34f;font-size:10px;text-transform:uppercase}.news-ticker-item span{color:#fff}.news-ticker-separator{color:#f8d34f;font-size:14px}.news-ticker-more{flex:none;color:#fff;font-size:11px;font-weight:850;text-decoration:underline;text-underline-offset:3px}.news-ticker:hover .news-ticker-motion{animation-play-state:paused}.news-ticker-empty .news-ticker-window{font-size:12px}@keyframes newsTickerMove{from{transform:translateX(0)}to{transform:translateX(-50%)}}@media(prefers-reduced-motion:reduce){.news-ticker-motion{animation:none;white-space:normal}}@media(max-width:600px){.news-ticker{gap:8px;padding:9px}.news-ticker-motion{font-size:11px;animation-duration:68s}.news-ticker-more{font-size:10px}}.news-home-section{margin-top:34px}.news-home-grid{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:14px;margin-top:15px}.news-card{background:var(--surface,#fff);border:1px solid var(--line,#e5ebf4);border-radius:14px;overflow:hidden;min-width:0}.news-card img{width:100%;height:170px;object-fit:cover;background:#edf2fa}.news-card-body{padding:15px}.news-card h2,.news-card h3{font-size:16px;line-height:1.4;margin:8px 0;color:var(--ink,#17243b)}.news-card p{font-size:13px;color:var(--muted,#66758c);margin:0 0 11px}.news-card a,.news-detail-live>a{color:var(--blue,#1746a2);font-weight:800;font-size:12px}.news-meta{display:flex;align-items:center;gap:8px;flex-wrap:wrap;font-size:11px;color:var(--muted,#66758c)}.news-breaking-label{background:#b42318;color:white;border-radius:5px;padding:3px 6px;font-size:10px}.breaking-news-strip{display:flex;gap:12px;align-items:center;padding:11px 14px;background:#fff5f5;border:1px solid #f2d2d2;border-radius:10px;margin:12px 0}.breaking-news-strip>b{flex:none;color:#b42318;font-size:11px}.breaking-news-strip a{font-size:12px;font-weight:750;margin-right:10px}.news-empty{grid-column:1/-1;padding:22px;border:1px dashed var(--line,#e5ebf4);border-radius:12px;color:var(--muted,#66758c);background:var(--surface,#fff)}.news-detail-live{max-width:850px;margin:0 auto;background:var(--surface,#fff);border:1px solid var(--line,#e5ebf4);border-radius:16px;padding:clamp(18px,4vw,34px)}.news-detail-live h1{font-size:clamp(26px,4vw,38px);line-height:1.2}.news-detail-live img{width:100%;max-height:430px;object-fit:cover;border-radius:12px;margin:18px 0}.news-detail-summary{font-size:17px;color:var(--muted,#66758c)}.news-detail-body{white-space:pre-wrap;overflow-wrap:anywhere;line-height:1.85}.news-detail-live[hidden]{display:none}
@media(max-width:760px){.news-home-grid{grid-template-columns:1fr}.news-card img{height:180px}.breaking-news-strip{align-items:flex-start;flex-direction:column}}
""";
def shell(title, description, path, body, active="", robots="index,follow", schema=None, ads_enabled=True):
    canonical = BASE + path
    ads_script = f'<script async src="https://pagead2.googlesyndication.com/pagead/js/adsbygoogle.js?client={ADSENSE_CLIENT}" crossorigin="anonymous"></script>' if ads_enabled else ""
    jsonld = ""
    if schema:
        jsonld = '<script type="application/ld+json">' + json.dumps(schema, ensure_ascii=False).replace("</", "<\\/") + "</script>"
    org = {"@context":"https://schema.org","@type":"Organization","name":"KamuPusula","alternateName":"Kamu Pusula","url":BASE+"/","description":"Türkiye genelindeki kamu personel alım ilanlarını takip etme platformu."}
    website = {"@context":"https://schema.org","@type":"WebSite","name":"KamuPusula","alternateName":"Kamu Pusula","url":BASE+"/","inLanguage":"tr-TR","publisher":{"@type":"Organization","name":"KamuPusula"}}
    base_schema = '<script type="application/ld+json">'+json.dumps({"@context":"https://schema.org","@graph":[org,website]},ensure_ascii=False)+'</script>'
    return f'''<!doctype html><html lang="tr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="theme-color" content="#14243a">
<title>{esc(title)}</title><meta name="description" content="{esc(description[:300])}"><meta name="robots" content="{robots}"><link rel="canonical" href="{esc(canonical)}"><meta name="google-site-verification" content="NZGyJdZ85vSvgLttz_1owg21U26RekCiClDYCxZL9lc">
<link rel="icon" href="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 100 100'%3E%3Crect width='100' height='100' rx='22' fill='%23143b83'/%3E%3Cpath d='M22 74V27h13l15 19 15-19h13v47H64V49L50 66 36 49v25z' fill='white'/%3E%3C/svg%3E">
<meta property="og:type" content="website"><meta property="og:locale" content="tr_TR"><meta property="og:site_name" content="KamuPusula"><meta property="og:title" content="{esc(title)}"><meta property="og:description" content="{esc(description[:200])}"><meta property="og:url" content="{esc(canonical)}"><meta property="og:image" content="{esc(BASE + "/assets/og-kamupusula.svg")}"><meta property="og:image:type" content="image/svg+xml"><meta property="og:image:width" content="1200"><meta property="og:image:height" content="630"><meta name="twitter:card" content="summary_large_image"><meta name="twitter:title" content="{esc(title)}"><meta name="twitter:description" content="{esc(description[:200])}"><meta name="twitter:image" content="{esc(BASE + "/assets/og-kamupusula.svg")}">
{base_schema}{jsonld}{ads_script}<link rel="manifest" href="/site.webmanifest"><link rel="stylesheet" href="/assets/site.css"><link rel="stylesheet" href="/assets/professional-theme.css?v=20261210-3"><script defer src="https://unpkg.com/lucide@0.468.0/dist/umd/lucide.min.js"></script></head><body>{nav(active)}{body}{footer()}{mobile_quick_nav(active)}<script defer src="/assets/site.js"></script><script>document.addEventListener("DOMContentLoaded",function(){{if(window.lucide&&typeof window.lucide.createIcons==="function"){{window.lucide.createIcons();}}}});</script><script>(function(){{try{{var k="kp_analytics_vid",sid=localStorage.getItem(k);if(!sid){{sid=(crypto.randomUUID?crypto.randomUUID():"xxxxxxxx-xxxx-4xxx-yxxx-xxxxxxxxxxxx".replace(/[xy]/g,function(z){{var q=Math.random()*16|0;return(z==="x"?q:(q&3|8)).toString(16)}}));localStorage.setItem(k,sid)}}var ua=navigator.userAgent||"",device=/tablet|ipad/i.test(ua)?"tablet":/mobile|android|iphone/i.test(ua)?"mobile":"desktop",ref="";try{{ref=document.referrer?new URL(document.referrer).hostname:""}}catch(e){{}}fetch("{CLIENT_API}/analytics/track",{{method:"POST",mode:"cors",headers:{{"Content-Type":"application/json"}},body:JSON.stringify({{visitor_id:sid,path:location.pathname,referrer:ref,device:device}}),keepalive:true}}).catch(function(){{}})}}catch(e){{}}}})();</script></body></html>'''

def page_hero(title, subtitle, path, crumb="Ana sayfa"):
    return f'''<section class="page-hero"><div class="container"><div class="breadcrumbs"><a href="/">Ana sayfa</a> &nbsp;›&nbsp; {esc(crumb)}</div><h1>{esc(title)}</h1><p>{esc(subtitle)}</p></div></section>'''

def ad_slot(name, placement="display"):
    # Reserved, clearly labelled slots prevent layout shifts when an ad is served.
    return '<div class="ad-slot ad-slot-' + esc(placement) + '" data-ad-placement="' + esc(name) + '"><span class="ad-label">Reklam</span></div>'

def make_content_page(path, title, desc, active, inner, crumb=None, robots="index,follow", schema=None, ads_enabled=None):
    no_ads_paths = {"/gizlilik/", "/kullanim-kosullari/", "/iletisim/", "/hakkimizda/", "/ilanlar/", "/kurumlar/", "/tercih-robotu/", "/site-haritasi/", "/lise-mezunu-kamu-personel-alimi/", "/onlisans-mezunu-memur-alimi/", "/lisans-mezunu-memur-alimi/"}
    no_ads = path in no_ads_paths or path.startswith("/kurum/") or path.startswith("/sehir/") or ads_enabled is False
    sidebar_ad = "" if no_ads else ad_slot("guide-sidebar", "rectangle")
    body = page_hero(title, desc, path, crumb or title) + f'<main class="container"><div class="content-layout"><article class="prose">{inner}</article><aside class="side-stack"><div class="side-card"><h3>Güncel kamu ilanları</h3><p>Yeni personel alımlarını inceleyin, son başvuru tarihlerini kontrol edin.</p><a class="button-primary" href="/ilanlar/">İlanları görüntüle →</a></div>{sidebar_ad}<div class="side-card"><h3>Güvenli başvuru hatırlatması</h3><p>Başvurunuzu yalnızca ilgili kurumun resmî sistemi üzerinden yapın. KamuPusula sizden ücret veya başvuru bilgisi istemez.</p></div></aside></div></main>'
    if schema is None:
        schema = {"@context":"https://schema.org","@type":"WebPage","name":title,"description":desc,"url":BASE+path,"inLanguage":"tr-TR","breadcrumb":{"@type":"BreadcrumbList","itemListElement":[{"@type":"ListItem","position":1,"name":"Ana sayfa","item":BASE+"/"},{"@type":"ListItem","position":2,"name":title,"item":BASE+path}]}}
    page = shell(title+" | KamuPusula",desc,path,body,active,robots,schema,ads_enabled=not no_ads)
    # Every evergreen, legal, FAQ and SEO guide page must be written to the
    # static publish directory. Returning HTML alone silently left these URLs
    # in navigation and sitemap while the files themselves did not exist.
    dest = OUT / path.strip("/") / "index.html"
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(page, encoding="utf-8")
    return path

def publish_preference_robot(jobs):
    """Publish an explainable, browser-local job matching assistant without an external AI API."""
    cities = sorted({str(j.get("city") or "").strip() for j in jobs if str(j.get("city") or "").strip() and fold(j.get("city")) not in ("turkiye geneli", "turkiye", "genel")})
    kinds = sorted({str(j.get("recruitment_type") or "").strip() for j in jobs if str(j.get("recruitment_type") or "").strip()})
    records = []
    for job in jobs:
        rules = job.get("eligibility_rules") or {}
        if isinstance(rules, str):
            try: rules = json.loads(rules)
            except Exception: rules = {}
        if not isinstance(rules, dict): rules = {}
        records.append({
            "id": job.get("id"), "title": str(job.get("title") or "Kamu personel alımı"),
            "institution": str(job.get("institution") or ""), "city": str(job.get("city") or ""),
            "kind": str(job.get("recruitment_type") or ""), "deadline": str(job.get("application_end_date") or job.get("deadline") or ""),
            "url": job_url(job), "source": safe_http_url(job.get("source_url")),
            "rules": rules, "text": str(job_text(job) or "")[:5000]
        })
    data = json.dumps(records, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    city_options = "".join(f'<option value="{esc(x)}">{esc(x)}</option>' for x in cities) + '<option value="Belirtilmemiş">Şehir belirtilmemiş</option>'
    kind_options = "".join(f'<option value="{esc(x)}">{esc(x)}</option>' for x in kinds)
    inner = f"""
<style>
.robot-intro{{background:linear-gradient(135deg,#102b56,#2155b5);color:#fff;border-radius:20px;padding:25px;margin:0 0 22px}}
.robot-intro p{{color:#e5edff;margin:7px 0 0}}.robot-form{{background:#fff;border:1px solid var(--line);border-radius:18px;padding:22px;box-shadow:var(--shadow)}}
.robot-fields{{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:15px}}.robot-field label{{display:block;font-weight:750;font-size:13px;margin-bottom:6px}}
.robot-field input,.robot-field select{{width:100%;min-height:45px;border:1px solid #d9e1ed;border-radius:10px;padding:9px 11px;background:#fff;color:var(--ink)}}
.robot-actions{{display:flex;gap:10px;flex-wrap:wrap;margin-top:18px}}.robot-actions button{{border:0;border-radius:10px;padding:12px 17px;font-weight:800;cursor:pointer}}
.robot-run{{background:var(--blue);color:#fff}}.robot-reset{{background:#eef2f8;color:#33445f}}
.robot-privacy{{font-size:12px;color:var(--muted);margin:12px 0 0}}.robot-results{{margin-top:25px}}.robot-result-head{{display:flex;justify-content:space-between;gap:12px;align-items:center;flex-wrap:wrap}}
.robot-card{{background:#fff;border:1px solid var(--line);border-radius:16px;padding:18px;margin:13px 0;box-shadow:0 7px 22px #17243a08}}
.robot-card h3{{font-size:17px;line-height:1.4;margin:8px 0}}.robot-card-meta{{display:flex;gap:8px;flex-wrap:wrap;color:var(--muted);font-size:12px}}
.robot-score-row{{display:flex;align-items:center;gap:12px;margin:12px 0 7px}}.robot-score{{font-size:24px;font-weight:900;color:var(--blue);min-width:62px}}
.robot-meter{{height:8px;background:#edf1f7;border-radius:99px;overflow:hidden;flex:1}}.robot-meter span{{display:block;height:100%;background:linear-gradient(90deg,#2d69cf,#16a36c);border-radius:99px}}
.robot-reasons{{font-size:13px;color:#52627a;margin:8px 0}}.robot-badge{{font-size:11px;font-weight:800;border-radius:30px;padding:4px 9px;background:#eaf2ff;color:#2456a8}}
.robot-badge.warn{{background:#fff3dc;color:#94600c}}.robot-badge.bad{{background:#ffeded;color:#a32e2e}}
.robot-card-links{{display:flex;gap:14px;flex-wrap:wrap;margin-top:12px;font-size:13px;font-weight:800;color:var(--blue)}}
.robot-empty{{padding:24px;text-align:center;background:#fff;border:1px dashed #cbd5e1;border-radius:15px;color:var(--muted)}}
@media(max-width:640px){{.robot-fields{{grid-template-columns:1fr}}.robot-form{{padding:15px}}.robot-intro{{padding:19px}}}}
</style>
<div class="robot-intro"><span class="robot-badge">ÜCRETSİZ · HARİCİ YAPAY ZEKÂ API'Sİ YOK</span><h2 style="color:#fff;margin:12px 0 0">Sana uygun kamu ilanlarını bulalım.</h2><p>Eğitimini, bölümünü, KPSS puanını ve tercihlerini gir. KamuPusula ilanları açık kurallarla karşılaştırsın; neden eşleştiğini veya hangi bilginin eksik olduğunu görebil.</p></div>
<form class="robot-form" id="preference-form">
  <h2 style="margin:0 0 15px">Tercih profilin</h2>
  <div class="robot-fields">
    <div class="robot-field"><label for="pr-education">Öğrenim düzeyi</label><select id="pr-education"><option value="">Seçiniz</option><option>Lise</option><option>Ön lisans</option><option>Lisans</option><option>Yüksek lisans</option><option>Doktora</option></select></div>
    <div class="robot-field"><label for="pr-department">Mezuniyet bölümün</label><input id="pr-department" maxlength="160" placeholder="Örn. Büro Yönetimi ve Yönetici Asistanlığı"></div>
    <div class="robot-field"><label for="pr-score-type">KPSS puan türün</label><select id="pr-score-type"><option value="">Belirtmek istemiyorum</option><option>KPSS P3</option><option>KPSS P93</option><option>KPSS P94</option></select></div>
    <div class="robot-field"><label for="pr-score">KPSS puanın</label><input id="pr-score" type="number" min="0" max="100" step="0.01" placeholder="Örn. 78.45"></div>
    <div class="robot-field"><label for="pr-year">KPSS sınav yılın</label><input id="pr-year" type="number" min="2000" max="2100" placeholder="Örn. 2024"></div>
    <div class="robot-field"><label for="pr-city">Tercih ettiğin şehir</label><select id="pr-city"><option value="">Tüm şehirler</option>{city_options}</select></div>
    <div class="robot-field"><label for="pr-kind">Tercih ettiğin kadro türü</label><select id="pr-kind"><option value="">Tüm kadro türleri</option>{kind_options}</select></div>
  </div>
  <div class="robot-actions"><button class="robot-run" type="submit">Bana uygun ilanları bul →</button><button class="robot-reset" type="button" id="pr-clear">Profili temizle</button></div>
  <p class="robot-privacy">Profilin bu tarayıcıda saklanır; sunucuya veya harici bir yapay zekâ servisine gönderilmez. Ortak cihazlarda profilini temizlemeyi unutma.</p>
</form>
<section class="robot-results" id="preference-results" aria-live="polite"><div class="robot-result-head"><h2>Tercihlerine göre ilanlar</h2><span id="pr-count" class="muted small">Profilini doldurup eşleştirmeyi başlat.</span></div><div id="pr-list"><div class="robot-empty">Bilgilerini girerek ilan eşleştirmesini başlatabilirsin.</div></div></section>
<p class="notice"><strong>Önemli:</strong> Bu araç ilan metninde açıkça yapılandırılmış koşulları ve tercihlerini karşılaştıran kural tabanlı bir ön değerlendirmedir; resmî uygunluk kararı, başvuru kabulü veya işe yerleşme garantisi vermez. Özellikle bölüm, yaş, belge ve özel şartları resmî duyurudan kontrol et.</p>
<script type="application/json" id="preference-job-data">{data}</script>
<script>
(function(){{
 const jobs=JSON.parse(document.getElementById('preference-job-data').textContent||'[]');
 const form=document.getElementById('preference-form'),out=document.getElementById('pr-list'),count=document.getElementById('pr-count');
 const key='kp_preference_profile_v1';
 const norm=v=>String(v||'').toLocaleLowerCase('tr').normalize('NFD').replace(/[\u0300-\u036f]/g,'').replace(/ı/g,'i').replace(/[^a-z0-9]+/g,' ').trim().replace(/^kpss\s*/,'');
 const value=id=>document.getElementById(id).value.trim();
 const profile=()=>({{education:value('pr-education'),department:value('pr-department'),scoreType:value('pr-score-type'),score:value('pr-score')===''?null:Number(value('pr-score')),year:value('pr-year')===''?null:Number(value('pr-year')),city:value('pr-city'),kind:value('pr-kind')}});
 const save=()=>{{try{{localStorage.setItem(key,JSON.stringify(profile()))}}catch(e){{}}}};
 try{{const p=JSON.parse(localStorage.getItem(key)||'null');if(p){{document.getElementById('pr-education').value=p.education||'';document.getElementById('pr-department').value=p.department||'';document.getElementById('pr-score-type').value=p.scoreType||'';document.getElementById('pr-score').value=p.score??'';document.getElementById('pr-year').value=p.year??'';document.getElementById('pr-city').value=p.city||'';document.getElementById('pr-kind').value=p.kind||''}}}}catch(e){{}}
 function arr(v){{if(Array.isArray(v))return v;if(typeof v==='string')return v.split(/[,;/|]/).map(x=>x.trim()).filter(Boolean);return []}}
 function evaluate(job,p){{
  const r=job.rules||{{}},reasons=[],unknown=[];let points=0,total=0,hardFail=false,checked=0;
  function criterion(label,weight,actual,allowed,strict=true){{
   allowed=arr(allowed);if(!allowed.length)return;
   if(!actual){{unknown.push(label+' bilgisi gerekli');return}}
   total+=weight;checked++;
   const ok=allowed.some(x=>norm(x)===norm(actual));
   if(ok){{points+=weight;reasons.push(label+' uyumlu')}}
   else{{reasons.push(label+' ilan şartıyla uyuşmuyor');if(strict)hardFail=true}}
  }}
  if(arr(r.education_levels).length)criterion('Öğrenim',30,p.education,r.education_levels);
  else unknown.push('İlanın öğrenim şartı yapılandırılmamış');
  criterion('Bölüm',30,p.department,r.departments);
  const kt=arr(r.kpss_score_types),min=r.kpss_min_score,years=arr(r.kpss_exam_years);
  const hasKpssRule=kt.length||min!==undefined&&min!==null||years.length;
  const jobTextNorm=String(job.text||'').toLocaleLowerCase('tr').normalize('NFD').replace(/[\u0300-\u036f]/g,'').replace(/ı/g,'i');
  const kpssNotRequired=r.kpss_required===false||/kpss\s*(?:siz|puani\s*(?:aranmaz|istenmez|aranmamaktadir)|sarti\s*(?:aranmaz|aranmamaktadir|aranmaksizin|yoktur))/.test(jobTextNorm);
  if(hasKpssRule){{
   if(!p.scoreType||p.score===null||years.length&&!p.year)unknown.push('KPSS puan türü, puanı ve gerekiyorsa sınav yılı gerekli');
   else{{total+=25;checked++;const typeOk=!kt.length||kt.some(x=>norm(x)===norm(p.scoreType));const scoreOk=min===undefined||min===null||p.score>=Number(min);const yearOk=!years.length||(p.year!==null&&years.some(x=>Number(x)===p.year));const ok=typeOk&&scoreOk&&yearOk;if(ok){{points+=25;reasons.push('KPSS bilgisi yapılandırılmış koşulla uyumlu')}}else{{reasons.push('KPSS puan türü, sınav yılı veya taban puan koşulu uyuşmuyor');hardFail=true}}}}
  }}else if(!kpssNotRequired)unknown.push('İlanın KPSS şartı yapılandırılmamış');
  if(p.city){{total+=10;checked++;if(!job.city)unknown.push('İlanın şehir bilgisi belirtilmemiş');else if(norm(job.city).includes(norm(p.city))||norm(p.city).includes(norm(job.city))){{points+=10;reasons.push('Şehir tercihi uyumlu')}}else reasons.push('Farklı şehir (tercih filtresi)')}}
  if(p.kind){{total+=5;checked++;if(norm(job.kind)===norm(p.kind)){{points+=5;reasons.push('Kadro tercihi uyumlu')}}else reasons.push('Farklı kadro türü (tercih filtresi)')}}
  if(p.department&&!arr(r.departments).length){{
   const words=norm(p.department).split(' ').filter(x=>x.length>2),hay=norm(job.title+' '+job.text);
   if(words.length){{total+=10;checked++;if(words.some(w=>hay.includes(w))){{points+=10;reasons.push('Bölüm anahtar kelimesi ilanda geçiyor')}}else unknown.push('Bölümün için açık mezuniyet şartı yapılandırılmamış')}}
  }}
  const score=total?Math.round(points/total*100):0;
  const status=hardFail?'Uygun değil':unknown.length?'Şartı belirsiz':checked?'Uygun':'Şartı belirsiz';
  return {{score,status,reasons,unknown,hardFail,checked}};
 }}
 function node(tag,cls,txt){{const el=document.createElement(tag);if(cls)el.className=cls;if(txt!==undefined)el.textContent=txt;return el}}
 function render(p){{
  const ranked=jobs.map(j=>({{job:j,result:evaluate(j,p)}})).sort((a,b)=>(a.result.hardFail-b.result.hardFail)||(b.result.score-a.result.score));
  const meaningful=ranked.filter(x=>x.result.checked||x.result.unknown.length);
  count.textContent=meaningful.length+' ilan değerlendirildi · '+ranked.filter(x=>x.result.status==='Uygun').length+' uygun ilan';
  out.replaceChildren();
  if(!meaningful.length){{out.append(node('div','robot-empty','Henüz değerlendirilebilecek yeterli ilan veya profil bilgisi yok.'));return}}
  meaningful.forEach(({{job,result}})=>{{
   const card=node('article','robot-card'),top=node('div','robot-card-meta');
   top.append(node('span','robot-badge'+(result.hardFail?' bad':result.unknown.length?' warn':''),result.status));
   top.append(node('span','',job.institution||'Kurum belirtilmemiş'));if(job.city)top.append(node('span','',job.city));if(job.kind)top.append(node('span','',job.kind));
   card.append(top,node('h3','',job.title));
   const scoreRow=node('div','robot-score-row');scoreRow.append(node('strong','robot-score',result.checked?('%'+result.score):'—'));
   const meter=node('div','robot-meter'),fill=node('span');fill.style.width=result.score+'%';meter.append(fill);scoreRow.append(meter);card.append(scoreRow);
   const explanation=[...result.reasons,...result.unknown.map(x=>'Kontrol: '+x)];card.append(node('p','robot-reasons',explanation.length?explanation.join(' · '):'Bu ilan için yapılandırılmış koşul bulunamadı; resmî metni incele.'));
   if(result.hardFail)card.append(node('p','robot-reasons','Bu ilan mevcut profil bilgilerinle eşleşmiyor. Yine de resmî duyurudaki tüm şartları kontrol edebilirsin.'));
   const links=node('div','robot-card-links'),detail=node('a','', 'İlan detayını incele →');detail.href=job.url;links.append(detail);
   if(job.source){{const src=node('a','', 'Resmî duyuru');src.href=job.source;src.target='_blank';src.rel='noopener noreferrer';links.append(src)}}
   card.append(links);out.append(card);
  }});
 }}
 form.addEventListener('submit',e=>{{e.preventDefault();save();render(profile())}});
 document.getElementById('pr-clear').addEventListener('click',()=>{{form.reset();try{{localStorage.removeItem(key)}}catch(e){{}}count.textContent='Profil temizlendi';out.replaceChildren(node('div','robot-empty','Yeni tercihlerini girerek eşleştirmeyi başlat.'))}});
}})();
</script>
"""
    page = shell("Akıllı Tercih Robotu | KamuPusula",
                 "Eğitim, bölüm, KPSS puanı, şehir ve kadro tercihlerini ilanlarla karşılaştıran ücretsiz ve açıklanabilir kamu personel ilanı eşleştirme aracı.",
                 "/tercih-robotu/", page_hero("Akıllı Tercih Robotu",
                 "Profilini oluştur; eğitim, bölüm, KPSS ve şehir tercihlerinle eşleşen kamu ilanlarını açıklamalarıyla keşfet.",
                 "/tercih-robotu/", "Tercih Robotu") + '<main class="container" style="padding:30px 0 60px"><div class="content-layout"><article class="prose">' + inner + '</article><aside class="side-stack"><div class="side-card"><h3>Nasıl eşleştiriyoruz?</h3><p>Önce ilanda yapılandırılmış zorunlu şartlar kontrol edilir. Ardından şehir ve kadro tercihleri puanlamaya katılır.</p></div><div class="side-card"><h3>Gizlilik</h3><p>Tercih profilin yalnızca bu tarayıcıda saklanır; harici bir yapay zekâ servisine gönderilmez.</p></div><div class="side-card"><h3>Başvuru güvenliği</h3><p>Son kararı vermeden önce kurumun resmî ilanını mutlaka oku.</p><a href="/ilan-dogrulama/">İlan doğrulama rehberi →</a></div></aside></div></main>',
                 "tercih", "index,follow",
                 {"@context":"https://schema.org","@type":"WebPage","name":"KamuPusula Akıllı Tercih Robotu","description":"Kamu personel ilanlarını adayın eğitim, bölüm, KPSS ve şehir tercihleriyle açıklanabilir şekilde eşleştiren ücretsiz araç.","url":BASE+"/tercih-robotu/","inLanguage":"tr-TR"})
    dest = OUT / "tercih-robotu" / "index.html"
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(page, encoding="utf-8")
    return "/tercih-robotu/"



def homepage_experience_panel(jobs):
    """Create new visitor-facing career discovery panels from current listings."""
    education_counts = Counter()
    education_unclassified = 0
    for job in jobs:
        levels = job_education_filter(job)
        matched = False
        for key, label in (("lise", "Lise"), ("on lisans", "Ön lisans"), ("lisans", "Lisans")):
            if key in levels:
                education_counts[label] += 1
                matched = True
        if not matched:
            education_unclassified += 1
    if education_unclassified:
        education_counts["Belirtilmemiş"] = education_unclassified
    kind_counts = Counter((str(j.get("recruitment_type") or "Türü belirtilmemiş").strip() or "Türü belirtilmemiş") for j in jobs)
    # Percentages use the full active-listing denominator. Multi-level listings
    # can appear in more than one named category; unclassified is exclusive.
    education_total = len(jobs)
    education_rows = "".join(
        f'<div class="career-bar-row"><span>{esc(label)}</span><div class="career-bar" role="img" aria-label="{round(count/education_total*100) if education_total else 0}%"><i style="width:{round(count/education_total*100) if education_total else 0}%"></i></div><b>{count}</b><small class="career-bar-percent">{round(count/education_total*100) if education_total else 0}%</small></div>'
        for label, count in education_counts.most_common()
    ) or '<p class="muted small">Öğrenim dağılımı bulunamadı.</p>'
    kind_total = sum(kind_counts.values())
    kind_rows = "".join(
        f'<div class="career-bar-row"><span>{esc(label[:32])}</span><div class="career-bar" role="img" aria-label="{round(count/kind_total*100) if kind_total else 0}%"><i style="width:{round(count/kind_total*100) if kind_total else 0}%"></i></div><b>{count}</b><small class="career-bar-percent">{round(count/kind_total*100) if kind_total else 0}%</small></div>'
        for label, count in kind_counts.most_common(5)
    ) or '<p class="muted small">Alım türü verisi bulunamadı.</p>'
    shortcuts = [("KPSS P3","Lisans mezunları","/kpss-p3-lisans/","P3"),("KPSS P93","Ön lisans mezunları","/kpss-p93-onlisans/","P93"),("KPSS P94","Lise mezunları","/kpss-p94-lise/","P94"),("Sözleşmeli","4/B ve diğer pozisyonlar","/sozlesmeli-personel-alimi/","4/B"),("Belediyeler","Memur, işçi ve diğer kadrolar","/belediye-personel-alimi/","81 il"),("Kurum rehberi","Kurumları ve ilan geçmişini keşfet","/kurumlar/","Kurumlar")]
    cards = "".join(f'<a class="career-shortcut" href="{href}"><span>{esc(kicker)}</span><strong>{esc(title)}</strong><small>{esc(tag)} <b aria-hidden="true">→</b></small></a>' for kicker,title,href,tag in shortcuts)
    checklist = ["Mezuniyet ve bölüm şartını kontrol ettim","KPSS puan türü, yılı ve taban puanını kontrol ettim","Yaş, sertifika, ehliyet ve özel şartları okudum","Gerekli belgeleri hazırladım","Son başvuru tarihini ve saatini doğruladım","Başvuruyu yalnızca resmî kurum kanalında yapacağım"]
    checks = "".join(f'<label class="candidate-check"><input type="checkbox" data-candidate-check="{i}"><span>{esc(item)}</span></label>' for i,item in enumerate(checklist,1))
    return f"""<section class="career-center section" aria-labelledby="career-center-title">
<div class="section-heading"><div><span class="widget-kicker">KAMUPUSULA KARİYER MERKEZİ</span><h2 id="career-center-title">Kariyer yolunu keşfet</h2><p>Öğrenim düzeyine, KPSS puan türüne ve kamu istihdam alanına göre doğru başlangıç noktasını seç.</p></div><a class="section-link" href="/kpss-rehberi/">Rehberleri incele →</a></div>
<div class="career-shortcuts">{cards}</div><div class="career-insights">
<article class="career-insight-card"><div class="career-insight-head"><div><span class="widget-kicker">CANLI İLAN VERİSİ</span><h3>Öğrenim düzeyine göre fırsatlar</h3></div><strong>{len(jobs):,}<small> aktif ilan</small></strong></div><div data-live-education-rows>{education_rows}</div><p class="career-footnote">Bir ilanda birden fazla öğrenim düzeyi aranabilir. Kaynakta düzey bilgisi bulunmayan ilanlar ayrıca sayılır.</p></article>
<article class="career-insight-card"><div class="career-insight-head"><div><span class="widget-kicker">İSTİHDAM PANOSU</span><h3>Alım türleri</h3></div><strong>{len(kind_counts):,}<small> tür</small></strong></div>{kind_rows}<p class="career-footnote">En sık görülen 5 tür gösterilir; yüzdeler tüm türü belirlenmiş ilan kayıtlarının toplamına göredir.</p></article></div>
<article class="candidate-checklist-panel"><div><span class="widget-kicker">BAŞVURUYA HAZIRLIK</span><h3>Başvuru öncesi kontrol listem</h3><p>İşaretlediklerin bu tarayıcıda saklanır. İlan şartlarını resmî duyurudan kontrol etmeyi unutma.</p></div><div class="candidate-checklist" data-candidate-checklist>{checks}</div><div class="candidate-progress"><span data-check-progress>0 / 6 tamamlandı</span><div class="candidate-progress-meter" role="progressbar" aria-label="Kontrol listesi tamamlanma oranı" aria-valuemin="0" aria-valuemax="100" aria-valuenow="0"><i data-check-progress-bar></i></div><strong data-check-percent>0%</strong><button type="button" data-check-reset>Listeyi sıfırla</button></div></article></section>"""


def application_checklist_markup():
    items = ["Mezuniyet ve bölüm şartını doğrula","KPSS puan türü, sınav yılı ve taban puanı kontrol et","Yaş, sertifika, ehliyet ve diğer özel şartları oku","İstenen belgeleri hazırla","Başvuru tarihini ve saatini resmî kaynaktan doğrula","Başvuruyu yalnızca kurumun resmî kanalında tamamla"]
    rows = "".join(f'<label class="candidate-check"><input type="checkbox" data-candidate-check="{i}"><span>{esc(item)}</span></label>' for i,item in enumerate(items,1))
    return f'<section class="candidate-checklist-panel detail-checklist"><div><span class="widget-kicker">BAŞVURU HAZIRLIĞI</span><h2>Başvuru öncesi kontrol listesi</h2><p>Kontrol ettiklerin bu tarayıcıda saklanır. Bu liste resmî uygunluk kararı değildir.</p></div><div class="candidate-checklist" data-candidate-checklist>{rows}</div><div class="candidate-progress"><span data-check-progress>0 / 6 tamamlandı</span><div class="candidate-progress-meter" role="progressbar" aria-label="Kontrol listesi tamamlanma oranı" aria-valuemin="0" aria-valuemax="100" aria-valuenow="0"><i data-check-progress-bar></i></div><strong data-check-percent>0%</strong><button type="button" data-check-reset>Listeyi sıfırla</button></div></section>'


def deduplicate_jobs(items):
    """Collapse exact imported copies while keeping distinct city, deadline and quota records."""
    unique = {}
    for job in items:
        source_identity = ""
        for entry in job.get("source_links") or []:
            if isinstance(entry, dict) and job_source_is_official(entry.get("source_url")):
                source_identity = safe_http_url(entry.get("source_url"))
                if source_identity:
                    break
        if not source_identity:
            source_identity = safe_http_url(job.get("source_url"))
        if source_identity:
            parsed_source = urlparse(source_identity)
            if (parsed_source.hostname or "").lower() == "memurobotu.com" and parsed_source.path.rstrip("/") == "/ilanlar/tumu":
                source_identity = ""
        key = ("source", source_identity) if source_identity else (
            "details",
            fold(clean_job_title(job.get("title"))),
            fold(job_institution_label(job)),
            fold(job_city_label(job)),
            str(job.get("application_end_date") or job.get("deadline") or ""),
            str(job.get("vacancy_count") if job.get("vacancy_count") is not None else ""),
        )
        if key not in unique:
            unique[key] = dict(job)
            continue
        current = unique[key]
        for field, value in job.items():
            if current.get(field) in (None, "", [], {}) and value not in (None, "", [], {}):
                current[field] = value
        current_text = len(job_source_text(current))
        incoming_text = len(job_source_text(job))
        if incoming_text > current_text:
            current["description"] = job.get("description") or current.get("description")
            current["ai_readable_content"] = job.get("ai_readable_content") or current.get("ai_readable_content")
            current["requirements"] = job.get("requirements") or current.get("requirements")
    return list(unique.values())


def main():
    fetched_jobs = fetch_listings()
    news_items = fetch_news()
    fetched_jobs = [j for j in fetched_jobs if j.get("id") is not None]
    jobs_before_dedup = [j for j in fetched_jobs if job_is_live(j) and job_has_source(j)]
    jobs = deduplicate_jobs(jobs_before_dedup)
    excluded_jobs = len(fetched_jobs) - len(jobs)
    jobs.sort(key=job_publication_sort_key)
    OUT.mkdir(parents=True, exist_ok=True)
    # Keep the universal detail route available on every static-site deploy.
    # Explicit rewrites protect it from path/extension fallback differences.
    (OUT/"_redirects").write_text(
        "/ilan-detay /ilan-detay/index.html 200\n"
        "/ilan-detay/ /ilan-detay/index.html 200\n"
        "/ilan-detay/* /ilan-detay/index.html 200\n",
        encoding="utf-8",
    )
    (OUT/"assets").mkdir(exist_ok=True)
    (OUT/"assets/turkiye_iller.geojson").write_text((ROOT/"turkiye_iller.geojson").read_text(encoding="utf-8"), encoding="utf-8")
    (OUT/"assets/og-kamupusula.svg").write_text((ROOT/"og-kamupusula.svg").read_text(encoding="utf-8"), encoding="utf-8")
    (OUT/"assets/dynamic-detail.js").write_text((ROOT/"dynamic-detail.js").read_text(encoding="utf-8"), encoding="utf-8")
    (OUT/"assets/comments.js").write_text((ROOT/"comments.js").read_text(encoding="utf-8"), encoding="utf-8")
    (OUT/"assets/site.css").write_text(CSS + "\n" + (ROOT/"design.css").read_text(encoding="utf-8"), encoding="utf-8")
    (OUT/"assets/professional-theme.css").write_text((ROOT/"professional-theme.css").read_text(encoding="utf-8"), encoding="utf-8")
    (OUT/"assets/professional-home.css").write_text((ROOT/"professional-home.css").read_text(encoding="utf-8"), encoding="utf-8")
    preference_robot_path = publish_preference_robot(jobs)
    js = r"""
(function(){
 const $=s=>document.querySelector(s);
 const norm=s=>String(s||'').toLocaleLowerCase('tr').normalize('NFD').replace(/[\u0300-\u036f]/g,'').replace(/ı/g,'i').replace(/[^a-z0-9]+/g,' ').trim();
 const read=(k,d)=>{try{return JSON.parse(localStorage.getItem(k)||JSON.stringify(d))}catch(e){return d}};
 const write=(k,v)=>localStorage.setItem(k,JSON.stringify(v));
 const saved=()=>read('kp_favorites',[]);
 document.addEventListener('click',async e=>{
  const fav=e.target.closest('[data-favorite]');if(fav){const id=String(fav.dataset.favorite),a=saved(),has=a.includes(id);write('kp_favorites',has?a.filter(x=>x!==id):[...a,id]);fav.classList.toggle('is-saved',!has);const label=fav.querySelector('span');if(label)label.textContent=has?'Kaydet':'Kaydedildi';else fav.textContent=has?'Kaydet':'Kaydedildi';fav.title=has?'Favorilere ekle':'Favorilerden çıkar';return}
  const share=e.target.closest('[data-share-url]');if(share){const wa='https://wa.me/?text='+encodeURIComponent(share.dataset.shareTitle+' - '+share.dataset.shareUrl);window.open(wa,'_blank','noopener');return}
 });
 document.querySelectorAll('[data-favorite]').forEach(b=>{const yes=saved().includes(String(b.dataset.favorite));b.classList.toggle('is-saved',yes);const label=b.querySelector('span');if(label)label.textContent=yes?'Kaydedildi':(b.closest('.detail-share-actions')?'Favorilere ekle':'Kaydet');else b.textContent=yes?'Kaydedildi':'Kaydet';b.title=yes?'Favorilerden çıkar':'Favorilere ekle'});
 function matches(card,f){const d=card.dataset,requested=Number(f.minKpss||0),actual=Number(d.kpssMin);return (!norm(f.q)||d.search.includes(norm(f.q)))&&(!norm(f.city)||d.city.includes(norm(f.city)))&&(!norm(f.kind)||d.kind.includes(norm(f.kind)))&&(!norm(f.education)||d.education.includes(norm(f.education)))&&(!norm(f.kpss)||d.kpss.includes(norm(f.kpss)))&&(!requested||(d.kpssMin!==""&&Number.isFinite(actual)&&actual>=requested))}
 const form=$('#listing-search');
 if(form){
  const params=new URLSearchParams(location.search);
  ['q','city','kind','education','kpss','min_kpss','sort'].forEach(k=>{const el=form.elements[k];if(el&&params.get(k))el.value=params.get(k)});
  const cards=[...document.querySelectorAll('.listing-page-grid .job-grid [data-job]')],grid=document.querySelector('.listing-page-grid .job-grid');
  const fitPanel=$('#fit-mode-panel'),fitToggle=$('[data-fit-toggle]'),fitGroups=fitPanel?.querySelector('.fit-groups');
  const fitFields={education:$('#fit-education'),kpss:$('#fit-kpss'),city:$('#fit-city')};
  const savedFit=read('kp_fit_profile',{});
  Object.keys(fitFields).forEach(k=>{if(fitFields[k]&&savedFit[k])fitFields[k].value=savedFit[k]});
  let fitMode=false;
  const classify=card=>{
   const edu=norm(card.dataset.education),score=norm(card.dataset.kpss),city=norm(card.dataset.city);
   let uncertain=false,wrong=false;
   if(!fitFields.education?.value&&!fitFields.kpss?.value&&!fitFields.city?.value)uncertain=true;
   const wantedEdu=fitFields.education?.value||'',wantedScore=fitFields.kpss?.value||'',wantedCity=fitFields.city?.value||'';
   if(wantedEdu){if(!edu||edu.includes('belirtilmemis'))uncertain=true;else if(!edu.includes(norm(wantedEdu)))wrong=true}
   const noKpss=score.includes('siz')||score.includes('aranmaz')||score.includes('istenmez');
   if(wantedScore){if(score.includes('belirtilmemis'))uncertain=true;else if(wantedScore==='kpsssiz'){if(!noKpss)wrong=true}else if(!score.includes(norm(wantedScore))&&!noKpss)wrong=true}
   if(wantedCity){if(!city||city.includes('belirtilmemis'))uncertain=true;else if(!city.includes(norm(wantedCity))&&!city.includes('turkiye geneli'))wrong=true}
   return wrong?'bad':uncertain?'unknown':'good';
  };
  const empty=document.createElement('div');empty.className='empty';empty.hidden=true;empty.innerHTML='<strong>Bu filtrelerle eşleşen ilan bulunamadı.</strong>Yakın şehirleri deneyin veya filtreleri temizleyin.<div class="empty-actions"><button type="button" id="nearby-empty">Bana yakın ilanları bul</button><button type="button" id="clear-empty">Filtreleri temizle</button></div>';if(grid)grid.appendChild(empty);
  const run=()=>{
   const f={q:form.elements.q.value,city:form.elements.city.value,kind:form.elements.kind.value,education:form.elements.education.value,kpss:form.elements.kpss.value,minKpss:form.elements.min_kpss?.value||''},sort=form.elements.sort.value,favs=saved(),onlyFav=params.get('favorites')==='1';let n=0;
   cards.forEach(card=>{const ok=matches(card,f)&&(!onlyFav||favs.includes(String(card.dataset.id)));card.hidden=!ok;if(ok)n++});
   const visible=cards.filter(x=>!x.hidden);
   visible.sort((a,b)=>sort==='deadline'?(a.dataset.deadline||'9999').localeCompare(b.dataset.deadline||'9999'):sort==='vacancy'?Number(b.dataset.vacancy||0)-Number(a.dataset.vacancy||0):(b.dataset.posted||'').localeCompare(a.dataset.posted||''));
   if(fitMode&&fitGroups){
    const buckets={good:[],unknown:[],bad:[]};
    visible.forEach(card=>{const state=classify(card);buckets[state].push(card);let mark=card.querySelector('.fit-status');if(!mark){mark=document.createElement('span');mark.className='fit-status';card.querySelector('.job-card-top')?.appendChild(mark)}mark.textContent=state==='good'?'Uygun':state==='unknown'?'Şartı belirsiz':'Uygun değil';mark.dataset.fitState=state});
    Object.keys(buckets).forEach(key=>{const target=fitGroups.querySelector('[data-fit-results="'+key+'"]');target.replaceChildren();buckets[key].forEach(card=>target.appendChild(card));target.parentElement.hidden=buckets[key].length===0});
    fitGroups.hidden=n===0;grid.hidden=n!==0;
   }else{
    cards.forEach(card=>{const mark=card.querySelector('.fit-status');if(mark)mark.remove();grid.insertBefore(card,empty)});
    grid.hidden=false;if(fitGroups)fitGroups.hidden=true;
   }
   empty.hidden=n!==0;
   const out=$('#result-count');if(out)out.textContent=fitMode?(n+' ilan · '+fitGroups.querySelectorAll('[data-fit-state="good"]').length+' uygun'):(n+' ilan gösteriliyor');
  };
  form.addEventListener('submit',e=>{e.preventDefault();run();const p=new URLSearchParams(new FormData(form));history.replaceState({},'',location.pathname+'?'+p.toString());document.querySelector('.filter-sheet')?.classList.remove('is-open');const t=document.querySelector('[data-filter-toggle]');if(t){t.setAttribute('aria-expanded','false');t.innerHTML='Filtreleri aç <span aria-hidden="true">⌃</span>'}});
  form.addEventListener('change',run);form.addEventListener('input',e=>{if(e.target.name==='q'||e.target.name==='city')run()});
  fitToggle?.addEventListener('click',()=>{fitMode=!fitMode;fitToggle.setAttribute('aria-pressed',String(fitMode));fitToggle.textContent=fitMode?'Sana uygun modunu kapat':'Sana uygun modunu aç';if(fitGroups)fitGroups.hidden=!fitMode;run()});
  Object.entries(fitFields).forEach(([key,field])=>field?.addEventListener('change',()=>{const profile={};Object.entries(fitFields).forEach(([k,v])=>profile[k]=v?.value||'');write('kp_fit_profile',profile);if(fitMode)run()}));
  run();
  document.addEventListener('click',e=>{if(e.target.id==='clear-empty'){form.reset();params.delete('favorites');history.replaceState({},'',location.pathname);run()}if(e.target.id==='nearby-empty')$('#nearby-button')?.click()});
  const near=$('#nearby-button');if(near)near.addEventListener('click',()=>{if(!navigator.geolocation){alert('Bu tarayıcı konum bilgisini desteklemiyor.');return}near.disabled=true;near.textContent='Konum alınıyor…';navigator.geolocation.getCurrentPosition(pos=>{let best=null,dist=Infinity;Object.entries(CITY_CENTERS).forEach(([name,p])=>{const d=Math.hypot((p[0]-pos.coords.latitude)*111,(p[1]-pos.coords.longitude)*85);if(d<dist){dist=d;best=name}});form.elements.city.value=best||'';near.disabled=false;near.textContent='Bana yakın';run()},()=>{near.disabled=false;near.textContent='Bana yakın';alert('Konum izni alınamadı. Şehir alanından il seçebilirsiniz.')},{timeout:9000,maximumAge:600000})});
  const alertBtn=$('#save-alert');if(alertBtn)alertBtn.addEventListener('click',async()=>{if(!('Notification'in window)){alert('Tarayıcı bildirimi desteklenmiyor.');return}let permission=Notification.permission;if(permission==='default')permission=await Notification.requestPermission();if(permission!=='granted'){alert('İlan alarmı için tarayıcı bildirim izni gerekli.');return}const f={q:form.elements.q.value,city:form.elements.city.value,kind:form.elements.kind.value,education:form.elements.education.value,kpss:form.elements.kpss.value,minKpss:form.elements.min_kpss?.value||''};const ids=cards.filter(c=>matches(c,f)).map(c=>String(c.dataset.id));const alerts=read('kp_alerts',[]);alerts.push({filters:f,seen:ids,created:Date.now()});write('kp_alerts',alerts);alert('Bu tarayıcıda ilan alarmı kuruldu. Yeni eşleşmeleri görmek için KamuPusula açık olmalı.')});
 }
 const alertCards=[...document.querySelectorAll('[data-job]')],alerts=read('kp_alerts',[]);if(alertCards.length&&alerts.length&&'Notification'in window&&Notification.permission==='granted'){alerts.forEach(a=>{const fresh=alertCards.filter(c=>matches(c,a.filters)&&!a.seen.includes(String(c.dataset.id)));if(fresh.length)new Notification('KamuPusula: yeni uygun ilan',{body:fresh.length+' yeni ilan filtrelerinle eşleşiyor.',tag:'kp-new-jobs'});a.seen=[...new Set([...a.seen,...fresh.map(c=>String(c.dataset.id))])].slice(-300)});write('kp_alerts',alerts)}

 const netInputs=['gy-correct','gy-wrong','gk-correct','gk-wrong'].map(id=>document.getElementById(id));if(netInputs.every(Boolean)){const calc=()=>{const v=netInputs.map(x=>Math.max(0,Math.min(60,Number(x.value)||0)));const net=(v[0]-v[1]/4)+(v[2]-v[3]/4);const out=document.getElementById('kpss-net-result');if(out)out.textContent='Toplam net: '+net.toLocaleString('tr-TR',{minimumFractionDigits:2,maximumFractionDigits:2})+' · GY: '+(v[0]-v[1]/4).toLocaleString('tr-TR',{minimumFractionDigits:2,maximumFractionDigits:2})+' · GK: '+(v[2]-v[3]/4).toLocaleString('tr-TR',{minimumFractionDigits:2,maximumFractionDigits:2})};netInputs.forEach(x=>x.addEventListener('input',calc));calc()}
 const CITY_CENTERS={"Adana":[37,35.32],"Adıyaman":[37.76,38.28],"Afyonkarahisar":[38.75,30.54],"Ağrı":[39.72,43.05],"Amasya":[40.65,35.83],"Ankara":[39.93,32.86],"Antalya":[36.9,30.7],"Artvin":[41.18,41.82],"Aydın":[37.85,27.84],"Balıkesir":[39.65,27.89],"Bilecik":[40.14,29.98],"Bingöl":[38.89,40.5],"Bitlis":[38.4,42.11],"Bolu":[40.74,31.61],"Burdur":[37.72,30.29],"Bursa":[40.19,29.06],"Çanakkale":[40.15,26.41],"Çankırı":[40.6,33.62],"Çorum":[40.55,34.96],"Denizli":[37.78,29.09],"Diyarbakır":[37.91,40.23],"Edirne":[41.68,26.56],"Elazığ":[38.67,39.22],"Erzincan":[39.75,39.49],"Erzurum":[39.9,41.27],"Eskişehir":[39.77,30.52],"Gaziantep":[37.07,37.38],"Giresun":[40.91,38.39],"Gümüşhane":[40.46,39.48],"Hakkâri":[37.57,43.74],"Hatay":[36.2,36.16],"Isparta":[37.76,30.56],"Mersin":[36.8,34.63],"İstanbul":[41.01,28.97],"İzmir":[38.42,27.14],"Kars":[40.6,43.1],"Kastamonu":[41.38,33.78],"Kayseri":[38.72,35.49],"Kırklareli":[41.74,27.23],"Kırşehir":[39.15,34.16],"Kocaeli":[40.77,29.92],"Konya":[37.87,32.48],"Kütahya":[39.42,29.98],"Malatya":[38.35,38.31],"Manisa":[38.62,27.43],"Kahramanmaraş":[37.58,36.93],"Mardin":[37.31,40.74],"Muğla":[37.22,28.36],"Muş":[38.73,41.49],"Nevşehir":[38.62,34.71],"Niğde":[37.97,34.68],"Ordu":[40.98,37.88],"Rize":[41.02,40.52],"Sakarya":[40.78,30.4],"Samsun":[41.29,36.33],"Siirt":[37.93,41.94],"Sinop":[42.03,35.15],"Sivas":[39.75,37.02],"Tekirdağ":[40.98,27.51],"Tokat":[40.31,36.55],"Trabzon":[41,39.72],"Tunceli":[39.11,39.55],"Şanlıurfa":[37.17,38.79],"Uşak":[38.68,29.41],"Van":[38.5,43.38],"Yozgat":[39.82,34.81],"Zonguldak":[41.45,31.79],"Aksaray":[38.37,34.03],"Bayburt":[40.26,40.23],"Karaman":[37.18,33.22],"Kırıkkale":[39.85,33.51],"Batman":[37.88,41.13],"Şırnak":[37.52,42.46],"Bartın":[41.63,32.34],"Ardahan":[41.11,42.7],"Iğdır":[39.92,44.04],"Yalova":[40.65,29.27],"Karabük":[41.2,32.62],"Kilis":[36.72,37.12],"Osmaniye":[37.07,36.25],"Düzce":[40.84,31.16]};
 const CITY_COUNTS=__CITY_COUNTS_JSON__;
 const cityMetric=name=>{const key=Object.keys(CITY_COUNTS).find(k=>norm(k)===norm(name));return key?CITY_COUNTS[key]:{count:0,ending:0}};
 const citySelect=$('#kp-city-select'),citySummary=$('#kp-city-summary'),cityLink=$('#kp-city-link'),needle=$('#kp-compass-needle');
 const updateCompass=name=>{
  if(!name)return;
  const metric=cityMetric(name),base=CITY_CENTERS['Ankara'],dest=CITY_CENTERS[name]||base;
  const dx=(dest[1]-base[1])*Math.cos((dest[0]+base[0])*Math.PI/360),dy=dest[0]-base[0];
  const bearing=Math.atan2(dx,dy)*180/Math.PI;
  if(needle)needle.style.transform='rotate('+bearing+'deg)';
  if(citySummary)citySummary.textContent=name+' ilinde '+metric.count+' ilan var; '+metric.ending+' ilan bu hafta sona eriyor.';
  if(cityLink){cityLink.href='/ilanlar/?city='+encodeURIComponent(name);cityLink.textContent=name+' ilanlarını görüntüle →'}
  if(citySelect)citySelect.value=name;
 };
 if(citySelect){citySelect.addEventListener('change',()=>updateCompass(citySelect.value));}
 const locateCity=()=>{if(!navigator.geolocation){alert('Konum bilgisi bu tarayıcıda desteklenmiyor.');return}const b=$('#kp-location-button');if(b){b.disabled=true;b.textContent='Konum aranıyor…'}navigator.geolocation.getCurrentPosition(pos=>{let best='',dist=Infinity;Object.entries(CITY_CENTERS).forEach(([name,p])=>{const d=Math.hypot((p[0]-pos.coords.latitude)*111,(p[1]-pos.coords.longitude)*85);if(d<dist){dist=d;best=name}});updateCompass(best);if(b){b.disabled=false;b.textContent='Konumumu bul'}},()=>{if(b){b.disabled=false;b.textContent='Konumumu bul'}alert('Konum izni alınamadı. Şehrini listeden seçebilirsin.')},{timeout:10000,maximumAge:600000})};
 const locationButton=$('#kp-location-button');if(locationButton)locationButton.addEventListener('click',locateCity);
 const map=$('#kp-turkey-map');
 if(map){
  const NS='http://www.w3.org/2000/svg',project=(lon,lat)=>[(lon-25.2)*48,(42.7-lat)*70],max=Math.max(1,...Object.values(CITY_COUNTS).map(x=>x.count));
  fetch('/assets/turkiye_iller.geojson').then(r=>{if(!r.ok)throw new Error('Harita verisi yüklenemedi');return r.json()}).then(geo=>{
   const labelBoxes=[];
   const pathFor=ring=>ring.map((p,i)=>{const q=project(p[0],p[1]);return (i?'L':'M')+q[0].toFixed(1)+','+q[1].toFixed(1)}).join(' ')+' Z';
   geo.features.forEach(feature=>{
    const name=feature.properties.il_adi,metric=cityMetric(name),ratio=metric.count/max;
    const fill=metric.count===0?'#dce8f5':ratio>.65?'#f28b82':ratio>.3?'#fbbc04':ratio>0?'#81c995':'#dce8f5';
    const paths=feature.geometry.type==='Polygon'?[feature.geometry.coordinates]:feature.geometry.coordinates;
    const d=paths.map(poly=>poly.map(pathFor).join(' ')).join(' ');
    const link=document.createElementNS(NS,'a');link.setAttribute('href','/ilanlar/?city='+encodeURIComponent(name));link.setAttribute('aria-label',name+' ilinde '+metric.count+' ilan');
    const shape=document.createElementNS(NS,'path');shape.setAttribute('d',d);shape.setAttribute('class','province-shape');shape.setAttribute('fill',fill);shape.setAttribute('fill-rule','evenodd');
    const title=document.createElementNS(NS,'title');title.textContent=name+' · '+metric.count+' ilan · '+metric.ending+' ilan bu hafta sona eriyor';shape.appendChild(title);link.appendChild(shape);map.appendChild(link);
    const center=CITY_CENTERS[name];if(!center)return;
    const [x,y]=project(center[1],center[0]),dot=document.createElementNS(NS,'circle');dot.setAttribute('cx',x);dot.setAttribute('cy',y);dot.setAttribute('r',metric.count?4.2:2.8);dot.setAttribute('class','province-center-dot');dot.setAttribute('fill',metric.count?'#c74c43':'#8091a8');map.appendChild(dot);
    const label=document.createElementNS(NS,'text'),labelWidth=Math.max(25,name.length*5.2);let chosen=y+14;
    for(const offset of [14,-14,23,-23,32,-32,41,-41]){const yy=y+offset,box={x:x-labelWidth/2-2,y:yy-10,w:labelWidth+4,h:13};if(!labelBoxes.some(b=>box.x<b.x+b.w&&box.x+box.w>b.x&&box.y<b.y+b.h&&box.y+box.h>b.y)){chosen=yy;labelBoxes.push(box);break}}
    if(Math.abs(chosen-y)>17){const leader=document.createElementNS(NS,'path');leader.setAttribute('d','M'+x+','+(y+3)+' L'+x+','+(chosen-11));leader.setAttribute('class','province-label-leader');map.appendChild(leader)}
    label.setAttribute('x',x);label.setAttribute('y',chosen);label.setAttribute('text-anchor','middle');label.setAttribute('class','province-label');label.textContent=name;label.style.pointerEvents='none';map.appendChild(label);
   });
  }).catch(()=>{const note=document.querySelector('.map-footnote');if(note)note.textContent='Harita sınır verisi şu anda yüklenemedi. Şehir listesinden ilanlara ulaşabilirsiniz.'});
 }
 document.querySelectorAll('[data-deadline-ts]').forEach(tile=>{const stamp=Number(tile.dataset.deadlineTs)*1000;const out=tile.querySelector('.deadline-tile-time');if(!out)return;const tick=()=>{const ms=stamp-Date.now();if(ms<=0){out.textContent='Son gün sona erdi';tile.classList.add('deadline-passed');return}const days=Math.floor(ms/86400000),hours=Math.floor(ms%86400000/3600000);out.textContent=days?days+' gün '+hours+' saat kaldı':hours+' saatten az kaldı'};tick();setInterval(tick,60000)});

 const candidateChecklistKey='kp_candidate_checklist_v1';
 const candidateChecklist=read(candidateChecklistKey,{});
 function refreshCandidateChecklist(){
  document.querySelectorAll('[data-candidate-checklist]').forEach(panel=>{
   let done=0;
   panel.querySelectorAll('[data-candidate-check]').forEach(input=>{
    input.checked=!!candidateChecklist[String(input.dataset.candidateCheck)];
    if(input.checked)done++;
   });
   const total=panel.querySelectorAll('[data-candidate-check]').length;
   const percent=total?Math.round(done/total*100):0;
   const progress=panel.parentElement.querySelector('[data-check-progress]');
   const meter=panel.parentElement.querySelector('.candidate-progress-meter');
   const percentLabel=panel.parentElement.querySelector('[data-check-percent]');
   if(progress)progress.textContent=done+' / '+total+' tamamlandı';
   if(meter){meter.setAttribute('aria-valuenow',String(percent));const fill=meter.querySelector('[data-check-progress-bar]');if(fill)fill.style.width=percent+'%';}
   if(percentLabel)percentLabel.textContent=percent+'%';
  });
 }
 refreshCandidateChecklist();
 document.addEventListener('change',e=>{
  const input=e.target.closest('[data-candidate-check]');if(!input)return;
  candidateChecklist[String(input.dataset.candidateCheck)]=input.checked;
  write(candidateChecklistKey,candidateChecklist);refreshCandidateChecklist();
 });
 document.addEventListener('click',e=>{
  const reset=e.target.closest('[data-check-reset]');if(!reset)return;
  Object.keys(candidateChecklist).forEach(key=>delete candidateChecklist[key]);
  write(candidateChecklistKey,candidateChecklist);refreshCandidateChecklist();
 });
 const comparedListings=new Map();
 let compareTray=null,compareDialog=null;
 function ensureCompareUI(){
  if(compareTray)return;
  compareTray=document.createElement('div');compareTray.className='compare-tray';compareTray.hidden=true;
  const count=document.createElement('span');count.dataset.compareCount=true;
  const open=document.createElement('button');open.type='button';open.textContent='Karşılaştır';open.dataset.compareOpen=true;
  const clear=document.createElement('button');clear.type='button';clear.textContent='Temizle';clear.dataset.compareClear=true;
  compareTray.append(count,open,clear);document.body.append(compareTray);
  compareDialog=document.createElement('div');compareDialog.className='compare-dialog';compareDialog.hidden=true;
  const panel=document.createElement('section');panel.className='compare-dialog-panel';panel.setAttribute('role','dialog');panel.setAttribute('aria-modal','true');panel.setAttribute('aria-label','İlan karşılaştırma');
  const heading=document.createElement('div');heading.className='compare-dialog-heading';
  const title=document.createElement('h2');title.textContent='İlanları karşılaştır';
  const close=document.createElement('button');close.type='button';close.textContent='Kapat';close.dataset.compareClose=true;
  heading.append(title,close);
  const table=document.createElement('div');table.dataset.compareTable=true;
  panel.append(heading,table);compareDialog.append(panel);document.body.append(compareDialog);
 }
 function renderCompareUI(){
  ensureCompareUI();compareTray.hidden=comparedListings.size===0;
  compareTray.querySelector('[data-compare-count]').textContent=comparedListings.size+' / 3 ilan seçildi';
  document.querySelectorAll('[data-compare]').forEach(button=>{
   const selected=comparedListings.has(String(button.dataset.compare));
   button.setAttribute('aria-pressed',String(selected));
   button.textContent=selected?'Seçildi':'Karşılaştır';
   button.classList.toggle('is-selected',selected);
  });
 }
 function openCompareUI(){
  if(!comparedListings.size)return;
  ensureCompareUI();
  const table=compareDialog.querySelector('[data-compare-table]');table.replaceChildren();
  const fields=[['İlan','title'],['Kurum','institution'],['Şehir','city'],['Alım türü','kind'],['Öğrenim','education'],['KPSS','kpss'],['İkamet','residency'],['Yaş','age'],['Kontenjan','vacancy'],['Son başvuru','deadline']];
  fields.forEach(([label,key])=>{
   const row=document.createElement('div');row.className='compare-row';
   const heading=document.createElement('strong');heading.textContent=label;row.append(heading);
   comparedListings.forEach(item=>{const cell=document.createElement('span');cell.textContent=item[key]||'Belirtilmemiş';row.append(cell)});
   table.append(row);
  });
  compareDialog.hidden=false;
 }
 document.addEventListener('click',e=>{
  const button=e.target.closest('[data-compare]');
  if(button){
   const id=String(button.dataset.compare);
   if(comparedListings.has(id))comparedListings.delete(id);
   else{
    if(comparedListings.size>=3){window.alert('Aynı anda en fazla 3 ilan karşılaştırabilirsin.');return}
    const card=button.closest('[data-job]');if(!card)return;
    const get=selector=>card.querySelector(selector)?.textContent?.trim()||'';
    comparedListings.set(id,{title:get('h3'),institution:get('.institution'),city:get('.job-meta span:nth-child(1)'),kind:get('.pill'),education:get('.decision-badge:nth-child(2)'),kpss:get('.decision-badge:nth-child(1)'),residency:get('.decision-badge:nth-child(3)'),age:get('.decision-badge:nth-child(4)'),vacancy:get('.job-meta span:nth-child(2)'),deadline:get('.deadline')});
   }
   renderCompareUI();return;
  }
  if(e.target.closest('[data-compare-open]')){openCompareUI();return}
  if(e.target.closest('[data-compare-clear]')){comparedListings.clear();renderCompareUI();return}
  if(e.target.closest('[data-compare-close]')||e.target===compareDialog){compareDialog.hidden=true}
 });
 document.addEventListener('keydown',e=>{if(e.key==='Escape'&&compareDialog&&!compareDialog.hidden)compareDialog.hidden=true});

 const filterSheet=document.querySelector('.filter-sheet');
 document.addEventListener('click',e=>{const toggle=e.target.closest('[data-filter-toggle]');if(toggle&&filterSheet){const open=filterSheet.classList.toggle('is-open');toggle.setAttribute('aria-expanded',String(open));toggle.innerHTML=open?'Filtreleri kapat <span aria-hidden="true">⌄</span>':'Filtreleri aç <span aria-hidden="true">⌃</span>'}});
 const displayRoot=document.documentElement;
 const displayTheme=read('kp_display_theme','light');
 if(displayTheme==='dark')displayRoot.classList.add('kp-dark');
 const savedFont=Math.max(14,Math.min(20,Number(read('kp_display_font',16))||16));
 displayRoot.style.setProperty('--kp-reading-size',savedFont+'px');
 document.querySelectorAll('[data-theme-toggle]').forEach(button=>{button.textContent=displayRoot.classList.contains('kp-dark')?'Açık tema':'Koyu tema'});
 document.addEventListener('click',e=>{
  const theme=e.target.closest('[data-theme-toggle]');
  if(theme){displayRoot.classList.toggle('kp-dark');const value=displayRoot.classList.contains('kp-dark')?'dark':'light';write('kp_display_theme',value);theme.textContent=value==='dark'?'Açık tema':'Koyu tema'}
  const font=e.target.closest('[data-font]');
  if(font){const current=parseFloat(getComputedStyle(displayRoot).getPropertyValue('--kp-reading-size'))||16;const next=Math.max(14,Math.min(20,current+(font.dataset.font==='larger'?1:-1)));displayRoot.style.setProperty('--kp-reading-size',next+'px');write('kp_display_font',next)}
  if(e.target.closest('[data-reading-toggle]'))document.body.classList.toggle('kp-reading-mode');
  if(e.target.closest('[data-print-page]'))window.print();
 });
})();

"""
    all_cards = "".join(job_card(j) for j in jobs) or '<div class="empty"><strong>Şu anda yayındaki ilan bulunmuyor.</strong>Yeni duyurular eklendikçe burada listelenecektir.</div>'
    home_ids = {str(j.get("id")) for j in jobs[:8]}
    cities = Counter(job_city_label(j) for j in jobs if job_city_label(j) not in ("Belirtilmemiş", "İlanda belirtilmemiş"))
    kinds = Counter((j.get("recruitment_type") or j.get("institution_type") or "").strip() for j in jobs if (j.get("recruitment_type") or j.get("institution_type") or "").strip())
    city_chips = "".join(f'<a class="chip" href="/ilanlar/?city={slugify(c)}">{esc(c)} <b>{n}</b></a>' for c,n in cities.most_common(8))
    kind_chips = "".join(f'<a class="chip" href="/ilanlar/?kind={slugify(k)}">{esc(k)}</a>' for k,n in kinds.most_common(10))
    institutions = Counter(job_institution_label(j) for j in jobs if job_institution_label(j) and job_institution_label(j) != "Kurum adı kaynakta belirtilmemiş")
    today = today_local()
    from datetime import timedelta
    def record_created_local_date(value):
        if not value: return None
        try:
            created = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
            if created.tzinfo is None:
                created = created.replace(tzinfo=ZoneInfo("UTC"))
            return created.astimezone(ZoneInfo("Europe/Istanbul")).date()
        except (TypeError, ValueError):
            return None
    # Count notices by their actual publication date, not the database ingestion timestamp.
    today_added = sum(1 for j in jobs if job_publication_date(j) == today)
    week_end = today + timedelta(days=7)
    week_deadline_jobs = [j for j in jobs if parsed_date(j.get("application_end_date") or j.get("deadline")) and today <= parsed_date(j.get("application_end_date") or j.get("deadline")) <= week_end]
    week_deadlines = len(week_deadline_jobs)
    upcoming_end = today + timedelta(days=30)
    ribbon_ids = {str(j.get("id")) for j in week_deadline_jobs}
    upcoming = sorted([j for j in jobs if str(j.get("id")) not in home_ids and str(j.get("id")) not in ribbon_ids and parsed_date(j.get("application_end_date") or j.get("deadline")) and week_end < parsed_date(j.get("application_end_date") or j.get("deadline")) <= upcoming_end], key=lambda j: parsed_date(j.get("application_end_date") or j.get("deadline")))[:10]
    upcoming_cards = "".join(f'<a class="deadline-timeline-item" href="{detail_url(j)}"><span class="timeline-date">{date_label(j.get("application_end_date") or j.get("deadline"))}</span><span class="timeline-content"><b>{esc(j.get("title") or "Personel alımı")}</b><small>{esc(j.get("institution") or "Kurum bilgisi")} · {esc(j.get("city") or "Şehir belirtilmemiş")}</small></span><span class="timeline-arrow" aria-hidden="true">→</span></a>' for j in upcoming) or '<div class="empty"><strong>Yaklaşan son başvuru tarihi bulunamadı.</strong></div>'
    institution_chips = "".join(f'<a class="chip institution-chip" href="/ilanlar/?q={slugify(name)}"><span title="{esc(name)}">{esc(name[:42] + ("…" if len(name)>42 else ""))}</span><b>{n} ilan</b></a>' for name,n in institutions.most_common(8)) + '<a class="chip institution-chip institution-all" href="/kurumlar/">Tüm kurumlar <span aria-hidden="true">→</span></a>'
    # Search-intent tag cloud: visible crawlable internal links based on common public recruitment queries.
    popular_searches = [
        "Sözleşmeli personel", "Memur alımı", "Kamu işçisi", "KPSS 2026",
        "Lise mezunu personel alımı", "Ön lisans mezunu alımı", "Lisans mezunu alımı",
        "KPSS P3", "KPSS P93", "KPSS P94", "Zabıta alımı", "İtfaiye eri alımı",
        "Sağlık personeli alımı", "Büro personeli alımı", "Destek personeli alımı",
        "Güvenlik görevlisi alımı", "Üniversite personel alımı", "Belediye personel alımı"
    ]
    tag_cloud = "".join(
        f'<a class="tag-cloud-link tag-size-{1 if idx < 5 else 2 if idx < 12 else 3}" href="/ilanlar/?q={slugify(term)}">{esc(term)}</a>'
        for idx, term in enumerate(popular_searches)
    )
    all_provinces = ["Adana","Adıyaman","Afyonkarahisar","Ağrı","Amasya","Ankara","Antalya","Artvin","Aydın","Balıkesir","Bilecik","Bingöl","Bitlis","Bolu","Burdur","Bursa","Çanakkale","Çankırı","Çorum","Denizli","Diyarbakır","Edirne","Elazığ","Erzincan","Erzurum","Eskişehir","Gaziantep","Giresun","Gümüşhane","Hakkâri","Hatay","Isparta","Mersin","İstanbul","İzmir","Kars","Kastamonu","Kayseri","Kırklareli","Kırşehir","Kocaeli","Konya","Kütahya","Malatya","Manisa","Kahramanmaraş","Mardin","Muğla","Muş","Nevşehir","Niğde","Ordu","Rize","Sakarya","Samsun","Siirt","Sinop","Sivas","Tekirdağ","Tokat","Trabzon","Tunceli","Şanlıurfa","Uşak","Van","Yozgat","Zonguldak","Aksaray","Bayburt","Karaman","Kırıkkale","Batman","Şırnak","Bartın","Ardahan","Iğdır","Yalova","Karabük","Kilis","Osmaniye","Düzce"]
    city_options = "".join(f'<option value="{esc(c)}"></option>' for c in all_provinces) + '<option value="Belirtilmemiş"></option>'
    institution_options = "".join(f'<option value="{esc(name)}"></option>' for name,n in institutions.most_common())
    app_store_url = "https://play.google.com/store/search?q=KamuPusula&c=apps"
    kind_select_options = ''.join(f'<option value="{esc(slugify(k))}">{esc(k)}</option>' for k,n in kinds.most_common())
    home_faq_items = [
        ("KamuPusula üzerinden doğrudan başvuru yapabilir miyim?","Hayır. KamuPusula ilanları keşfetmenize yardımcı olur. Başvurunuzu yalnızca ilanda belirtilen kurumun veya ÖSYM'nin resmî sistemi üzerinden yapın."),
        ("İlanların güncelliğini nasıl doğrularım?","Başvuru yapmadan önce ilanın resmî kaynak bağlantısını açın ve kurumun yayımladığı güncel duyuruyu esas alın."),
        ("KPSS puan türleri birbirinin yerine kullanılabilir mi?","Hayır. P3, P93 ve P94 farklı öğrenim düzeyleri için kullanılan puan türleridir. İlanda istenen puan türünü kontrol edin."),
        ("KamuPusula ücretsiz mi?","Web sitesindeki ilan keşif ve filtreleme özellikleri ücretsizdir. Başvuru işlemleri ilgili kurumun resmî kanallarında yapılır.")
    ]
    home_faq_html = '<div class="home-faq">' + "".join(f'<details class="faq-item"><summary>{esc(q)}</summary><p>{esc(a)}</p></details>' for q,a in home_faq_items) + '</div>'
    # City-level metrics used by the interactive Turkey map and compass.
    from datetime import timedelta
    city_metrics = {}
    for province in all_provinces:
        province_jobs = [j for j in jobs if fold(job_city_label(j)) == fold(province)]
        ending = sum(1 for j in province_jobs if parsed_date(j.get("application_end_date") or j.get("deadline")) and today_local() <= parsed_date(j.get("application_end_date") or j.get("deadline")) <= today_local() + timedelta(days=7))
        city_metrics[province] = {"count": len(province_jobs), "ending": ending}
    city_province_count = sum(1 for value in city_metrics.values() if value["count"] > 0)
    city_mapped_records = sum(value["count"] for value in city_metrics.values())
    city_unmapped_records = max(0, len(jobs) - city_mapped_records)
    city_chips = "".join(f'<a class="chip" href="/ilanlar/?city={slugify(province)}">{esc(province)} <b>{city_metrics[province]["count"]}</b></a>' for province in [name for name in sorted(all_provinces, key=lambda name: city_metrics[name]["count"], reverse=True) if city_metrics[name]["count"] > 0][:8])
    city_metrics_json = json.dumps(city_metrics, ensure_ascii=False, separators=(",", ":"))
    js = js.replace("__CITY_COUNTS_JSON__", city_metrics_json)
    (OUT/"assets/site.js").write_text(js, encoding="utf-8")
    # Use a rolling seven-day window, labelled accurately and rendered with a real SVG icon.
    deadline_ribbon = deadline_ribbon_markup(jobs)
    # The moving strip is for editorial news, not job deadlines.
    news_ticker_items = []
    for article in news_items[:12]:
        title = str(article.get("title") or "Kamu gündeminden haber").strip()
        category = str(article.get("category") or "Haber").strip()
        slug = str(article.get("slug") or "").strip()
        href = "/haberler/?slug=" + slug if slug else "/haberler/"
        news_ticker_items.append(f'<a class="news-ticker-item" href="{href}"><b>{esc(category)}</b><span>{esc(title)}</span></a>')
    if news_ticker_items:
        news_ticker_track = ' <span class="news-ticker-separator" aria-hidden="true">✦</span> '.join(news_ticker_items)
        news_ticker = (
            '<div class="news-ticker" role="region" aria-label="KamuPusula güncel haberleri">'
            '<span class="news-ticker-tag">KAMU HABERLERİ</span>'
            f'<div class="news-ticker-window"><div class="news-ticker-motion">{news_ticker_track}</div></div>'
            '<a class="news-ticker-more" href="/haberler/">Tüm haberler →</a></div>'
        )
    else:
        news_ticker = (
            '<div class="news-ticker news-ticker-empty" role="region" aria-label="KamuPusula haberleri">'
            '<span class="news-ticker-tag">KAMU HABERLERİ</span>'
            '<div class="news-ticker-window"><span>Güncel kamu haberleri burada yayımlanacak.</span></div>'
            '<a class="news-ticker-more" href="/haberler/">Haberleri gör →</a></div>'
        )
    def news_card_html(article):
        slug = str(article.get("slug") or "")
        title = str(article.get("title") or "KamuPusula haberi")
        summary = str(article.get("summary") or str(article.get("body") or "")[:190])
        image = str(article.get("image_url") or "").strip()
        image_html = f'<img src="{esc(image)}" alt="" loading="lazy">' if image.startswith(("https://","http://")) else ""
        breaking = '<span class="news-breaking-label">SON DAKİKA</span>' if article.get("is_breaking") else ""
        return f'<article class="news-card">{image_html}<div class="news-card-body"><div class="news-meta">{breaking}<span>{esc(article.get("category") or "Haber")}</span></div><h3>{esc(title)}</h3><p>{esc(summary)}</p><a href="/haberler/?slug={esc(slug)}">Haberi oku →</a></div></article>'
    news_cards = "".join(news_card_html(item) for item in news_items[:3])
    news_cards_all = "".join(news_card_html(item) for item in news_items)
    breaking_links = "".join(f'<a href="/haberler/?slug={esc(item.get("slug") or "")}">{esc(item.get("title") or "Son dakika")}</a>' for item in news_items if item.get("is_breaking"))
    news_empty = '<div class="news-empty">Henüz haber yayımlanmadı. Yeni haberler burada görünecek.</div>'
    news_home_section = f'<section class="section news-home-section"><div class="section-heading"><div><span class="section-kicker">KAMU GÜNDEMİ</span><h2>Son dakika ve güncel haberler</h2><p>Kamu, personel alımı ve sınav gündeminden gelişmeler.</p></div><a class="section-link" href="/haberler/">Tüm haberler →</a></div><div class="breaking-news-strip"><b>SON DAKİKA</b><div id="home-breaking-news">{breaking_links or "Güncel son dakika haberi bulunmuyor."}</div></div><div class="news-home-grid" id="home-news-grid">{news_cards or news_empty}</div></section>'
    province_options = "".join(f'<option value="{esc(c)}">{esc(c)}</option>' for c in all_provinces)
    home_map_compass = f'''<section class="section discovery-section"><div class="section-heading"><div><h2>Türkiye ilan haritası</h2><p>81 ilin haritası üzerinde ilan yoğunluğunu incele. İlan bulunan il sayısı ve kayıt sayısı ayrı gösterilir; bir ili seçerek ilanlarını görüntüleyebilirsin.</p></div><span class="map-legend"><i></i> İlan yoğunluğu</span></div><div class="discovery-grid"><article class="map-panel"><div class="map-panel-top"><b>Türkiye kamu ilanı haritası</b><span>81 il haritası · {city_province_count} ilde ilan · {city_mapped_records} kayıt · İl bilgisi yok: {city_unmapped_records}</span></div><div class="map-canvas-scroll"><svg id="kp-turkey-map" class="turkey-map" viewBox="0 0 980 500" role="img" aria-label="Türkiye’nin 81 il sınırını ve ilan yoğunluğunu gösteren harita"></svg></div><div class="map-footnote">İl renkleri ilan sayısını gösterir; her il adı seçilebilir. Sınır verisi OpenStreetMap katkıcılarından alınmıştır (ODbL 1.0).</div></article><article class="compass-panel"><div class="compass-kicker">KAMUPUSULA · ŞEHRİNİN PUSULASI</div><div class="compass-graphic" aria-hidden="true"><span class="compass-n">K</span><span class="compass-e">D</span><span class="compass-s">G</span><span class="compass-w">B</span><div class="compass-needle" id="kp-compass-needle"><i></i></div><div class="compass-hub"></div></div><label class="compass-select-label" for="kp-city-select">Şehrini seç</label><select id="kp-city-select"><option value="">Şehir seçin</option>{province_options}</select><button type="button" class="compass-location-button" id="kp-location-button">{icon_svg("map-pin")} Konumumu bul</button><p class="compass-summary" id="kp-city-summary" aria-live="polite">Şehrini seç veya konum izni ver; ilan pusulanı ayarlayalım.</p><a id="kp-city-link" class="compass-results-link" href="/ilanlar/">Şehir ilanlarını görüntüle →</a></article></div></section>'''
    home = f'''<section class="hero"><div class="container hero-grid"><div><span class="eyebrow"><i class="pulse"></i> KAMU PERSONEL ALIMLARI TEK PLATFORMDA</span><h1>Güncel {len(jobs):,} kamu ilanını tek yerde bul.</h1><p>Memur, sözleşmeli personel ve kamu işçisi alım ilanlarını tek yerde incele. Kurum, şehir ve alım türüne göre ara; başvuru öncesinde resmî kaynağı kontrol et.</p><form class="search-panel home-search" action="/ilanlar/" method="get" role="search" aria-label="Kamu personel ilanı ara"><input name="q" list="institution-options" aria-label="Kurum veya pozisyon" placeholder="Kurum veya pozisyon (örn. zabıt katibi)"><datalist id="institution-options">{institution_options}</datalist><div class="home-search-fields"><label><span>Şehir</span><input name="city" list="city-options" aria-label="Şehir" placeholder="Tüm şehirler"><datalist id="city-options">{city_options}</datalist></label><label><span>İlan türü</span><select name="kind" aria-label="İlan türü"><option value="">Tüm ilan türleri</option>{kind_select_options}</select></label></div><button type="submit">İlan ara&nbsp; →</button></form><div class="hero-note">Ücretsiz ilan keşfi · Resmî kaynak bağlantıları · Türkiye geneli</div></div><aside class="hero-visual"><div class="hero-visual-head"><span><i class="live-dot"></i> YAYINDAKİ DUYURULAR</span><span>GÜNCEL</span></div><div class="hero-count">{len(jobs):,}</div><div class="hero-count-label">güncel ilan yayında</div><div class="hero-mini-list"><div class="hero-mini-row"><span class="mini-icon">{icon_svg("search")}</span> Kurum ve pozisyona göre arama</div><div class="hero-mini-row"><span class="mini-icon">{icon_svg("map-pin")}</span> Şehir ve alım türüne göre filtre</div><div class="hero-mini-row"><span class="mini-icon">{icon_svg("check")}</span> Resmî duyuruya doğrudan bağlantı</div></div></aside></div></section>
    <div class="container stats-wrap"><div class="stats"><div class="stat"><strong>{len(jobs):,}</strong><span>AKTİF İLAN</span></div><div class="stat"><strong>{today_added:,}</strong><span>BUGÜN YAYIMLANAN</span></div><div class="stat"><strong>{week_deadlines:,}</strong><span>7 GÜN İÇİNDE SON BAŞVURU</span></div><div class="stat"><strong>{city_province_count:,}</strong><span>İLAN BULUNAN İL</span></div></div><p class="home-updated">İlan tarihleri ve başvuru koşulları düzenli kaynak kontrolleriyle güncellenir. Başvuru öncesinde resmî duyuruyu yeniden kontrol et.</p>{news_ticker}{deadline_ribbon}</div>
    <main class="container home-main">
      {ad_slot("home-top","leaderboard")}
      <div class="home-layout">
        <section class="home-feed" aria-label="Güncel kamu ilanları">
          {home_map_compass}
          <section class="section"><div class="section-heading"><div><h2>Güncel kamu ilanları</h2><p>En son eklenen personel alım duyuruları.</p></div><a class="section-link" href="/ilanlar/">Tüm ilanları gör →</a></div><div class="job-grid" data-live-home-feed>{all_cards}</div><nav class="home-pagination" data-home-pagination aria-label="Anasayfa ilan sayfaları"><button type="button" data-home-prev disabled>← Önceki</button><span data-home-page-label>Sayfa 1 / 1</span><button type="button" data-home-next disabled>Sonraki →</button></nav></section>
          <section class="section deadline-timeline"><div class="section-heading"><div><h2>Yaklaşan son başvuru tarihleri</h2><p>Önümüzdeki 8–30 gün içinde başvurusu sona erecek ilanlar.</p></div><a class="section-link" href="/ilanlar/?sort=deadline">Tüm tarihleri gör →</a></div><div class="deadline-timeline-list">{upcoming_cards}</div></section>
        </section>
        <aside class="home-side" aria-label="İlan keşif bağlantıları">
          <section class="widget"><div class="section-heading"><div><h2>Şehre göre ilanlar</h2><p>İlan bulunan şehirleri keşfedin.</p></div></div><div class="chip-list">{city_chips or '<span class="muted small">Şehir bilgileri ilanlarla birlikte listelenecek.</span>'}</div><a class="section-link home-side-link" href="/ilanlar/">Tüm ilanlar →</a></section>
          
          <section class="widget"><div class="section-heading"><div><h2>Öne çıkan kurumlar</h2><p>İlan sayısına göre en çok duyuru yayımlayan kurumlar.</p></div><a class="section-link" href="/kurumlar/">Tüm kurumlar →</a></div><div class="chip-list">{institution_chips or '<span class="muted small">Kurum bilgileri ilanlarla birlikte listelenecek.</span>'}</div></section>
          <section class="widget tag-cloud-widget"><div class="section-heading"><div><h2>Popüler ilan aramaları</h2><p>Kamu personel alımlarında en çok aranan konular.</p></div></div><nav class="tag-cloud" aria-label="Popüler kamu personel ilanı aramaları">{tag_cloud}</nav><p class="tag-cloud-note">Etiketleri seçerek ilgili ilanları listeleyebilirsiniz.</p></section>
        </aside>
      </div>
      {ad_slot("home-middle","leaderboard")}
      <section class="section"><div class="section-heading"><div><h2>KPSS puan türünü tanı</h2><p>Başvuru yapmadan önce ilandaki puan türünü ve öğrenim düzeyini birlikte kontrol et.</p></div><a class="section-link" href="/kpss-rehberi/">KPSS rehberini oku →</a></div><div class="widget-grid"><a class="widget kpss-filter-card" href="/ilanlar/?kpss=p3"><span class="widget-kicker">Lisans</span><h3>KPSS P3</h3><p class="muted small">P3 şartı belirtilen ilanları görüntüle →</p></a><a class="widget kpss-filter-card" href="/ilanlar/?kpss=p93"><span class="widget-kicker">Ön lisans</span><h3>KPSS P93</h3><p class="muted small">P93 şartı belirtilen ilanları görüntüle →</p></a><a class="widget kpss-filter-card" href="/ilanlar/?kpss=p94"><span class="widget-kicker">Ortaöğretim</span><h3>KPSS P94</h3><p class="muted small">P94 şartı belirtilen ilanları görüntüle →</p></a></div><p class="muted small">Bu bilgiler genel rehber niteliğindedir. Her ilanın özel şartları ve istenen puan türü farklı olabilir.</p></section>
      <section class="section"><div class="section-heading"><div><h2>KPSS ve kamu personel alımı rehberleri</h2><p>Öğrenim düzeyine ve alım türüne göre ayrıntılı başvuru rehberleri.</p></div></div><div class="chip-list"><a class="chip" href="/kpss-p3-lisans/">KPSS P3 lisans</a><a class="chip" href="/kpss-p93-onlisans/">KPSS P93 ön lisans</a><a class="chip" href="/kpss-p94-lise/">KPSS P94 ortaöğretim</a><a class="chip" href="/lise-mezunu-kamu-personel-alimi/">Lise mezunu kamu alımı</a><a class="chip" href="/onlisans-mezunu-memur-alimi/">Ön lisans memur alımı</a><a class="chip" href="/lisans-mezunu-memur-alimi/">Lisans memur alımı</a><a class="chip" href="/sozlesmeli-personel-alimi/">Sözleşmeli personel alımı</a><a class="chip" href="/belediye-personel-alimi/">Belediye personel alımı</a></div></section>
      <section class="section"><div class="section-heading"><div><h2>Güncellik ve güvenilir bilgi</h2><p>İlanı keşfederken hangi bilgiyi nereden doğrulayacağını bil.</p></div><a class="section-link" href="/ilan-dogrulama/">Yayın ilkelerimizi oku →</a></div><div class="feature-grid"><article class="feature"><span class="feature-icon">{icon_svg("refresh")}</span><h3>Güncel duyuru takibi</h3><p>Başvuru son tarihi geçmiş veya iptal edildiği belirtilen ilanlar ana keşif listesinden çıkarılır. Kaynakta sonradan yapılan değişiklikler için resmî duyuruyu yeniden kontrol et.</p></article><article class="feature"><span class="feature-icon">{icon_svg("compass")}</span><h3>Kaynağa dayalı bilgi</h3><p>İlan kartlarında kurum, şehir, tarih ve kaynak bağlantısı sunulur. Otomatik veri ayrıştırma hatasızlık garantisi vermez.</p></article><article class="feature"><span class="feature-icon">{icon_svg("check")}</span><h3>Başvuru kurumda yapılır</h3><p>KamuPusula bağımsız bilgilendirme platformudur. Başvuru şartları ve geçerli ilan metni için kurumun resmî duyurusu esastır.</p></article></div></section>
<section class="section osym-calendar-section"><div class="section-heading"><div><span class="widget-kicker">RESMÎ SINAV TAKVİMİ</span><h2>ÖSYM sınav takvimi</h2><p>ÖSYM takviminde yayımlanan yaklaşan başvuru ve sınav tarihleri.</p></div><a class="section-link" href="https://www.osym.gov.tr/Sayfa/SinavTakvimi/tr-TR" target="_blank" rel="noopener noreferrer">Canlı takvimi aç {icon_svg("arrow-up-right")}</a></div><div class="osym-calendar-grid"><article class="osym-date-card"><span>BAŞVURU</span><b>16–21 Aralık 2026</b><strong>2027 Kaymakamlık</strong><small>Nihai başvuru dönemi</small></article><article class="osym-date-card"><span>GEÇ BAŞVURU</span><b>29 Aralık 2026</b><strong>2027 Kaymakamlık</strong><small>Geç başvuru günü · 10.00–23.59</small></article><article class="osym-date-card"><span>SINAV</span><b>31 Ocak 2027</b><strong>2027 Kaymakamlık</strong><small>Sınav tarihi</small></article><article class="osym-date-card"><span>BAŞVURU</span><b>4–7 Ocak 2027</b><strong>e-YDS 2027/1 İngilizce</strong><small>Başvuru dönemi</small></article><article class="osym-date-card"><span>BAŞVURU</span><b>6–13 Ocak 2027</b><strong>e-TEP 2027/1 İngilizce</strong><small>Başvuru dönemi</small></article><article class="osym-date-card"><span>BAŞVURU</span><b>6–13 Ocak 2027</b><strong>2027 MEB-EKYS</strong><small>Başvuru dönemi</small></article><article class="osym-date-card"><span>BAŞVURU</span><b>12–20 Ocak 2027</b><strong>2027-YÖKDİL/1</strong><small>Başvuru dönemi</small></article></div><p class="osym-calendar-note">ÖSYM takvimi 10.12.2026 tarihinde kontrol edildi. Tarihler değişebilir; başvuru öncesinde resmî takvimi yeniden kontrol et.</p></section>
<section class="section"><div class="section-heading"><div><h2>KPSS net hesaplama</h2><p>Doğru ve yanlış sayılarını girerek netini hesapla. Bu araç resmî KPSS puanı tahmini değildir.</p></div><a class="section-link" href="/kpss-rehberi/">Puan türlerini öğren →</a></div><div class="widget"><div class="calculator-grid"><label>Genel Yetenek doğru<input id="gy-correct" type="number" min="0" max="60" value="0"></label><label>Genel Yetenek yanlış<input id="gy-wrong" type="number" min="0" max="60" value="0"></label><label>Genel Kültür doğru<input id="gk-correct" type="number" min="0" max="60" value="0"></label><label>Genel Kültür yanlış<input id="gk-wrong" type="number" min="0" max="60" value="0"></label></div><div class="calc-result" id="kpss-net-result">Toplam net: 0,00</div><p class="muted small">Net hesabı: doğru − yanlış / 4. KPSS puanı; sınavın standart sapması, ortalaması ve ÖSYM değerlendirme yöntemiyle hesaplanır. Kesin puan yalnızca ÖSYM sonuç belgesidir.</p></div></section>
<section class="section"><div class="notice"><b>Dolandırıcılığa karşı dikkat:</b> Kamu kadrosu veya işe yerleştirme vaadiyle kişisel hesaba ücret isteyenlere ödeme yapmayın. KamuPusula başvuru ücreti almaz. Başvuru ve ödeme adımlarını yalnızca kurumun resmî sayfasından yürüt.</div></section>
      <section class="section"><div class="section-heading"><div><h2>Sık sorulan sorular</h2><p>Kamu personel alımları hakkında kısa yanıtlar.</p></div><a class="section-link" href="/sss/">Tüm sorular →</a></div>{home_faq_html}</section>
      <section class="cta-band"><div><h2>Kamu ilanlarını daha yakından takip et.</h2><p>Yeni duyuruları takip et, şartları karşılaştır ve resmî başvuru kaynağına ulaş.</p></div><a class="button-light" href="/ilanlar/">Güncel ilanları keşfet →</a></section>
      <div class="notice">KamuPusula bağımsız bir bilgilendirme platformudur; resmî kurum değildir. İlan koşulları ve başvuru süreçlerinde ilgili kurumun güncel duyurusu esastır.</div>
    </main>'''
    home = home.replace('      <div class="home-layout">', homepage_experience_panel(jobs) + '\n      <div class="home-layout">', 1)
    home = home.replace('      <section class="cta-band">', news_home_section + '\n      <section class="cta-band">', 1)
    home_page = shell("KamuPusula | Güncel Kamu Personel ve Memur İlanları","KamuPusula bağımsız bir ilan takip platformudur; devlet kurumu değildir ve resmî hizmet sunmaz. Kamu personel ilanlarını keşfedin, başvuru için ilgili kurumun resmî duyurusunu kontrol edin.","/",home)
    home_editorial_css = r"""
<style id="kamupusula-editorial-home">
@import url('https://fonts.googleapis.com/css2?family=Fraunces:opsz,wght@9..144,500;9..144,600;9..144,700&family=Inter:wght@400;500;600;700;800&family=JetBrains+Mono:wght@500;600&display=swap');
:root{--kp-ink:#14243a;--kp-navy:#14243a;--kp-cream:#f5f1e8;--kp-paper:#fffdf8;--kp-red:#bd443b;--kp-gold:#c69b51;--kp-green:#477b64;--kp-blue:#577d9b}
body{font-family:Inter,system-ui,sans-serif!important;background:var(--kp-cream)!important;color:var(--kp-ink)!important}
.site-header{background:rgba(255,253,248,.96)!important;border-bottom:1px solid #ded7c9!important;backdrop-filter:blur(12px)}
.brand{font-family:Fraunces,Georgia,serif!important;font-size:23px!important;color:var(--kp-navy)!important;letter-spacing:-.8px!important}
.brand-mark{background:var(--kp-red)!important;border-radius:50%!important;box-shadow:none!important}
.brand small{font-family:Inter,sans-serif!important;color:#8b806f!important;letter-spacing:1.6px!important}
.nav-link,.nav-more summary{color:#4c5664!important;font-weight:700!important}
.nav-link.active,.nav-link:hover,.nav-more summary:hover{color:var(--kp-red)!important}
.nav-button,.button-primary{background:var(--kp-red)!important;border-radius:3px!important;box-shadow:none!important}
.hero{background:var(--kp-cream)!important;padding:76px 0 62px!important;border-bottom:1px solid #e2dacb}
.hero-grid{grid-template-columns:minmax(0,1.15fr) minmax(300px,.85fr)!important;gap:54px!important;align-items:center!important}
.hero .eyebrow{color:var(--kp-red)!important;font-size:10px!important;letter-spacing:2px!important;font-weight:800!important}
.hero .pulse{background:var(--kp-red)!important}
.hero h1{font-family:Fraunces,Georgia,serif!important;font-size:clamp(44px,5.6vw,76px)!important;line-height:1.02!important;letter-spacing:-2.6px!important;font-weight:600!important;color:var(--kp-navy)!important;max-width:760px!important}
.hero p{font-size:16px!important;line-height:1.85!important;color:#657080!important;max-width:620px!important}
.hero-note{color:#7f776a!important;font-size:11px!important}
.hero-visual{display:block!important;background:var(--kp-navy)!important;color:#fff!important;border-radius:4px!important;padding:30px!important;min-height:310px!important;box-shadow:12px 12px 0 #d9cbb4!important}
.hero-visual-head{color:#e5c88f!important;letter-spacing:1.8px!important;font-size:10px!important}
.hero-count{font-family:Fraunces,Georgia,serif!important;font-size:86px!important;line-height:1!important;color:#fff!important}
.hero-count-label{color:#d9dfeb!important}
.hero-mini-row{border-top:1px solid #ffffff25!important;color:#e6eaf0!important;padding:12px 0!important}
.hero-mini-row .mini-icon{color:#e5bd77!important}
.home-search{background:var(--kp-paper)!important;border:1px solid #ddd4c4!important;border-radius:3px!important;box-shadow:0 12px 30px #26364b0c!important;padding:14px!important}
.home-search input,.home-search select{border:1px solid #e3dccf!important;border-radius:2px!important;background:#fff!important;min-height:48px!important}
.home-search button,.search-panel button{background:var(--kp-red)!important;border-radius:2px!important;box-shadow:none!important}
.stats-wrap{padding-top:24px!important}
.stats{background:var(--kp-paper)!important;border:1px solid #e1d9ca!important;border-radius:3px!important;box-shadow:none!important}
.stat{padding:22px!important}
.stat strong{font-family:Fraunces,Georgia,serif!important;color:var(--kp-navy)!important;font-size:35px!important}
.stat span{font-size:9px!important;letter-spacing:1.4px!important;color:#827969!important}
.home-updated{color:#827969!important}
.news-ticker{border-radius:2px!important;background:#e9e1d3!important;color:var(--kp-navy)!important}
.news-ticker-tag{background:var(--kp-red)!important}
.home-main{padding-top:28px!important}
.home-layout{grid-template-columns:minmax(0,1fr) 310px!important;gap:30px!important}
.section{margin:38px 0!important}
.section-heading h2,.widget h2{font-family:Fraunces,Georgia,serif!important;font-size:30px!important;letter-spacing:-.6px!important;color:var(--kp-navy)!important}
.section-heading p{color:#777568!important}
.section-link,.text-link{color:var(--kp-red)!important;font-weight:800!important}
.widget,.side-card,.feature,.map-panel,.compass-panel,.job-card{background:var(--kp-paper)!important;border:1px solid #e1d9ca!important;border-radius:3px!important;box-shadow:none!important}
.widget{padding:22px!important}
.widget h3,.feature h3{font-family:Fraunces,Georgia,serif!important;color:var(--kp-navy)!important;font-size:21px!important}
.job-card{padding:22px!important;transition:transform .18s,border-color .18s!important}
.job-card:hover{transform:translateY(-3px)!important;border-color:#c6a77b!important;box-shadow:0 12px 28px #14243a0d!important}
.job-card h3{font-family:Fraunces,Georgia,serif!important;font-size:22px!important;line-height:1.2!important}
.job-card h3 a{color:var(--kp-navy)!important}
.job-card .pill{background:#f1e6d7!important;color:#8d493e!important;border-radius:2px!important}
.decision-badge{border-radius:2px!important;background:#f2eee6!important}
.deadline,.deadline-badge{color:var(--kp-green)!important}
.home-side .chip,.chip{border-radius:2px!important;background:#f0e9dd!important;color:#514d43!important}
.discovery-section{background:#ebe4d8!important;padding:28px!important;border:1px solid #ded3c1!important}
.map-panel,.compass-panel{background:var(--kp-paper)!important}
.compass-graphic{background:#f0e9dc!important}
.cta-band{background:var(--kp-navy)!important;border-radius:3px!important}
.cta-band h2{font-family:Fraunces,Georgia,serif!important;font-size:34px!important}
.button-light{border-radius:2px!important;color:var(--kp-navy)!important}
.notice{border-left:4px solid var(--kp-red)!important;background:#f0e8dc!important;border-radius:2px!important}
.site-footer{background:var(--kp-navy)!important}
.home-feed .job-grid{display:grid!important;grid-template-columns:minmax(0,1fr)!important;gap:17px!important}
.home-feed .job-card{display:flex!important;flex-direction:column!important;gap:0!important;padding:24px 27px!important;background:#fffdf8!important;border:1px solid #ded5c5!important;border-left:5px solid var(--kp-gold)!important;border-radius:3px!important;box-shadow:0 5px 18px #14243a08!important}
.home-feed .job-card:hover{border-color:#c6a77b!important;border-left-color:var(--kp-red)!important;transform:translateY(-2px)!important;box-shadow:0 13px 28px #14243a12!important}
.home-feed .job-card-top{display:flex!important;justify-content:space-between!important;align-items:center!important;margin-bottom:12px!important}
.home-feed .job-card .pill{display:inline-flex!important;background:#f4e9dc!important;color:#9b493e!important;border-radius:2px!important;padding:7px 10px!important;font-size:9px!important;letter-spacing:.8px!important;text-transform:uppercase!important}
.home-feed .job-card .posted-date{font-family:'JetBrains Mono',monospace!important;color:#898170!important;font-size:10px!important}
.home-feed .job-card h3{margin:0 0 8px!important;font-family:Fraunces,Georgia,serif!important;font-size:clamp(21px,2.2vw,27px)!important;line-height:1.18!important;letter-spacing:-.45px!important}
.home-feed .job-card h3 a{color:#14243a!important}
.home-feed .job-card .institution{font-size:12px!important;color:#786f61!important;font-weight:700!important;white-space:normal!important}
.home-feed .job-card .institution-kind{margin-top:8px!important;gap:7px!important;color:#8a806f!important}
.home-feed .job-card .job-meta{display:flex!important;gap:9px!important;margin:17px 0 0!important}
.home-feed .job-card .job-meta span{display:inline-flex!important;align-items:center!important;gap:6px!important;padding:7px 10px!important;background:#f1ede5!important;color:#56564f!important;border-radius:2px!important;font-size:10px!important}
.home-feed .job-card .job-meta svg{width:13px!important;height:13px!important}
.home-feed .job-card .decision-badges{display:flex!important;flex-wrap:wrap!important;gap:7px!important;margin-top:13px!important}
.home-feed .job-card .decision-badge{background:#f7f3eb!important;border:1px solid #e8dfd0!important;border-radius:2px!important;padding:7px 9px!important;color:#5c5a53!important;font-size:10px!important;line-height:1.4!important}
.home-feed .job-card .decision-badge b{color:#8e493f!important;font-weight:800!important}
.home-feed .job-card .decision-badge.known{background:#edf3ec!important;border-color:#dce8d9!important}
.home-feed .job-card .job-card-bottom{display:flex!important;align-items:center!important;justify-content:space-between!important;gap:16px!important;margin-top:19px!important;padding-top:15px!important;border-top:1px solid #e8e0d3!important}
.home-feed .job-card .deadline{font-size:11px!important;color:#477b64!important}
.home-feed .job-card .deadline-badge{border-radius:2px!important;padding:5px 8px!important}
.home-feed .job-card .job-actions{display:flex!important;align-items:center!important;justify-content:flex-end!important;gap:8px!important}
.home-feed .job-card .icon-action,.home-feed .job-card .compare-action,.home-feed .job-card .share-action{border:1px solid #ded5c5!important;background:transparent!important;border-radius:2px!important;color:#5b6470!important;padding:8px 10px!important;font-size:10px!important}
.home-feed .job-card .text-link{display:inline-flex!important;align-items:center!important;gap:5px!important;padding:9px 13px!important;background:#bd443b!important;color:white!important;border-radius:2px!important}
@media(max-width:900px){.home-feed .job-card{padding:19px!important}.home-feed .job-card .job-card-bottom{align-items:flex-start!important;flex-direction:column!important}.home-feed .job-card .job-actions{justify-content:flex-start!important}.home-feed .job-card h3{font-size:22px!important}}
@media(max-width:900px){
 .hero{padding:48px 0 38px!important}
 .hero-grid{grid-template-columns:1fr!important;gap:25px!important}
 .hero-visual{display:block!important;min-height:0!important;padding:22px!important}
 .hero-count{font-size:60px!important}
 .home-layout{grid-template-columns:1fr!important}
 .home-side{display:grid!important;grid-template-columns:1fr!important}
 .hero h1{font-size:clamp(42px,11vw,58px)!important}
 .discovery-section{padding:18px!important}
}
</style>
"""
    home_page = home_page.replace("</head>", home_editorial_css + "\n</head>", 1)
    home_page = home_page.replace("</head>", '<link rel="stylesheet" href="/assets/professional-home.css?v=20261210-3">\n</head>', 1)
    # Refresh the server-rendered homepage feed from the public approved-listings API.
    live_home_script = r"""
<script>
(function(){
 const grid=document.querySelector('[data-live-home-feed]');if(!grid)return;
 const esc=v=>String(v==null?'':v).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
 const slug=v=>String(v||'kamu-ilani').toLocaleLowerCase('tr-TR').normalize('NFKD').replace(/[\u0300-\u036f]/g,'').replace(/ı/g,'i').replace(/[^a-z0-9]+/g,'-').replace(/^-+|-+$/g,'').slice(0,85)||'kamu-ilani';
 const date=v=>{if(!v)return '';const raw=String(v).trim();let d;const m=raw.match(/^(\d{1,2})[./-](\d{1,2})[./-](\d{4})$/);if(m)d=new Date(m[3]+'-'+m[2].padStart(2,'0')+'-'+m[1].padStart(2,'0')+'T12:00:00+03:00');else d=new Date(raw.slice(0,10)+'T12:00:00+03:00');return isNaN(d)?'':d.toLocaleDateString('tr-TR')};
  const publicationDay=j=>{let v=j.announcement_start_date||j.published_at||j.publication_date||j.date_published||j.published_date||j.announcement_date;if(!v){const t=[j.description,j.ai_readable_content,j.requirements,j.full_text,j.source_text].filter(Boolean).join(' ');const m=t.match(/(?:ilan|yayın|duyuru)\s+tarihi\s*[:：-]?\s*(\d{1,2}[./-]\d{1,2}[./-]\d{4}|\d{4}-\d{2}-\d{2})/i);if(m)v=m[1]}if(!v)return '';const raw=String(v).trim(),m=raw.match(/^(\d{1,2})[./-](\d{1,2})[./-](\d{4})$/);if(m)return m[3]+'-'+m[2].padStart(2,'0')+'-'+m[1].padStart(2,'0');const d=new Date(raw.slice(0,10)+'T12:00:00+03:00');return isNaN(d)?'':d.toLocaleDateString('sv-SE',{timeZone:'Europe/Istanbul'})};
 const pager=document.querySelector('[data-home-pagination]');
 const cleanTitle=v=>String(v||'Kamu personel alımı').replace(/\s+/g,' ').replace(/\s+(?:edilecektir|yapılacaktır|alınacaktır)\s+20\d{2}.*$/i,'').replace(/\s+edilecektir$/i,'').replace(/\bDAİRE\b/gi,'Daire').replace(/\bBEDEN İŞÇİ(?:Sİ)? ALIMI\b/gi,'Beden İşçisi Alımı').trim();
 let homePage=1;
 function paginateHome(){
  if(!grid)return;
  const cards=[...grid.children].filter(el=>el.matches('.job-card'));
  const pageSize=8;
  const total=Math.max(1,Math.ceil(cards.length/pageSize));
  homePage=Math.min(Math.max(1,homePage),total);
  cards.forEach((card,index)=>{card.hidden=index<((homePage-1)*pageSize)||index>=(homePage*pageSize)});
  const label=pager?.querySelector('[data-home-page-label]');
  const prev=pager?.querySelector('[data-home-prev]'),next=pager?.querySelector('[data-home-next]');
  if(label)label.textContent='Sayfa '+homePage+' / '+total;
  if(prev)prev.disabled=homePage===1;
  if(next)next.disabled=homePage===total;
  if(pager)pager.hidden=cards.length<=8;
 }
 pager?.addEventListener('click',e=>{
  if(e.target.closest('[data-home-prev]'))homePage=Math.max(1,homePage-1);
  if(e.target.closest('[data-home-next]'))homePage++;
  paginateHome();
  grid.scrollIntoView({behavior:'smooth',block:'start'});
 });
 const homeFeedObserver=new MutationObserver(()=>{homePage=1;paginateHome()});
 homeFeedObserver.observe(grid,{childList:true});
 function render(j){
  // Runtime homepage cards must never point to a slug page that may not exist
  // until the next static rebuild after a bot import or title update.
  const url='/ilan-detay/?id='+encodeURIComponent(j.id),r=j.eligibility_rules||{};
  const title=cleanTitle(j.title);
  const list=v=>Array.isArray(v)?v.filter(Boolean).join(', '):(v||'');
  const positionText=(Array.isArray(j.positions)?j.positions:[]).map(p=>typeof p==='string'?p:(p&&typeof p==='object'?Object.values(p).filter(v=>v!==null&&v!==undefined).join(' '):'')).join(' ');
  const ruleText=JSON.stringify(r);
  const sourceText=[j.description,j.ai_readable_content,j.requirements,j.application_method,j.application_text,j.full_text,j.source_text,positionText,ruleText,JSON.stringify(j.ai_evidence||[])].filter(Boolean).join(' ');
  const fold=v=>String(v||'').normalize('NFKD').replace(/[\u0300-\u036f]/g,'').replace(/ı/g,'i').toLocaleLowerCase('tr-TR');
  let edu=list(r.education_levels||j.education_levels);
  if(!edu){const t=fold(sourceText),levels=[];if(/lise mezunu|ortaogretim|orta ogretim/.test(t))levels.push('Lise');if(/onlisans|on lisans/.test(t))levels.push('Ön lisans');if(/lisans mezunu|lisans program/.test(t))levels.push('Lisans');edu=levels.join(', ')}
  edu=edu||'İlanda belirtilmemiş';
  let dept=list(r.departments||r.department_requirement||r.department_condition||j.departments);
  if(!dept){const m=sourceText.match(/[^.\n]{0,90}(?:bölümünden|programından|mezunu|mezun olmak)[^.\n]{0,90}/i);dept=m?m[0].replace(/\s+/g,' ').trim():'İlanda belirtilmemiş'}
  let kpss=list(r.kpss_score_types||r.kpss_score_type||j.kpss_score_types||j.kpss_score_type);
  if(!kpss){const matches=[...sourceText.toUpperCase().matchAll(/\bKPSS\s*(P\s*[1-9]{1,2})\b|\b(P\s*[1-9]{1,2})\b/g)].map(m=>(m[1]||m[2]).replace(/\s+/g,''));kpss=matches.length?[...new Set(matches)].join(', '):(r.kpss_required===false?'KPSS şartı yok':'Belirtilmemiş')}
  let minScore=r.kpss_min_score??r.min_kpss_score??r.minimum_kpss_score??r.minimum_score??r.kpss_base_score??j.kpss_min_score??j.minimum_kpss_score;
  const positionRows=[...(Array.isArray(r.position_details)?r.position_details:[]),...(Array.isArray(r.positions)?r.positions:[]),...(Array.isArray(j.positions)&&j.positions.some(p=>p&&typeof p==='object')?j.positions.filter(p=>p&&typeof p==='object'):[])];
  const positionScores=positionRows.map(p=>p.kpss_min_score??p.min_kpss_score??p.minimum_kpss_score??p.minimum_score??p.kpss_base_score).filter(v=>v!==null&&v!==undefined&&v!=='').map(Number).filter(v=>Number.isFinite(v)&&v>=0&&v<=100);
  if(minScore===null||minScore===undefined||minScore===''){
   const found=[];const patterns=[/KPSS[^.\n;]{0,180}?(?:en az|asgari|taban|minimum)\s*[:：]?\s*(\d{2,3}(?:[,.]\d+)?)/ig,/(?:en az|asgari|taban|minimum)\s*[:：]?\s*(\d{2,3}(?:[,.]\d+)?)\s*(?:KPSS|puan)/ig,/(?:P\s*[1-9]{1,2})[^.\n;]{0,100}?(?:en az|asgari|taban|minimum)\s*(\d{2,3}(?:[,.]\d+)?)/ig];
   for(const re of patterns){let m;while((m=re.exec(sourceText))!==null){const n=Number(m[1].replace(',','.'));if(n>=0&&n<=100&&!found.includes(n))found.push(n)}}
   found.push(...positionScores);const scores=[...new Set(found)].sort((a,b)=>a-b);
   minScore=scores.length>1?'Kadroya göre '+scores[0]+'–'+scores[scores.length-1]:scores.length?'En az '+scores[0]:(r.kpss_required===false?'Yok':'Belirtilmemiş');
  }else minScore='En az '+minScore;
  if(positionScores.length>1){const scores=[...new Set(positionScores)].sort((a,b)=>a-b);minScore='Kadroya göre '+scores[0]+'–'+scores[scores.length-1]}
  const age=r.age_min||r.age_max?(r.age_min||'—')+' - '+(r.age_max||'—')+' yaş':'';
  const residency=list(r.residency_requirement||r.residence_requirement||r.residency_condition||r.residency||j.residency_requirement||j.residency)||((r.residency_required===false||r.residence_required===false)?'İkamet şartı yok':'');
  const publishedDay=publicationDay(j);const published=publishedDay?date(publishedDay):'';
  const posted=published?'<span class="posted-date">Yayın: '+esc(published)+'</span>':'';
  const period=j.application_start_date||j.application_end_date?date(j.application_start_date)+' - '+date(j.application_end_date):'Belirtilmemiş';
  const vacancy=j.vacancy_count==null?'Belirtilmemiş':String(j.vacancy_count);
  let institution=j.institution||'';
  if(!institution||/kurumlara göre|kurumlara gore|kurum bilgisi/i.test(institution)){
   const m=sourceText.match(/(?:kurum|işveren)\s*[:：-]\s*([^\n.;]{3,100})/i);
   const t=fold(j.title||'');
   institution=m?m[1].trim():t.includes('icisleri')?'İçişleri Bakanlığı':t.includes('doga koruma')?'Doğa Koruma ve Millî Parklar Genel Müdürlüğü':t.includes('dsi')?'Devlet Su İşleri Genel Müdürlüğü':t.includes('bogazici')?'Boğaziçi Üniversitesi':'Kurum adı kaynakta belirtilmemiş';
  }
  let institutionType=j.institution_type||'';
  if(/kurumlara göre|kurumlara gore|belirtilmemiş/i.test(institutionType))institutionType='';
  const kindText=String(j.recruitment_type||'').trim();
  const kind=/edilecektir|yapılacaktır|20\d{2}/i.test(kindText)||kindText.length>55?'Personel alımı':(kindText||'Personel alımı');
  let source='',official='';
  const officialHost=u=>{try{return /(^|\.)(gov\.tr|edu\.tr|bel\.tr|k12\.tr)$/i.test(new URL(u).hostname)}catch(e){return false}};
  (j.source_links||[]).some(x=>{try{const u=new URL(x.source_url),h=u.hostname.toLowerCase();if(/(^|\.)(gov\.tr|edu\.tr|bel\.tr|k12\.tr)$/.test(h)){official=u.href;return true}}catch(e){}return false});
  const direct=j.source_url||'';
  if(!official&&officialHost(direct))official=direct;
  const hasSource=!!official||!!direct;
  if(official)source='<a class="source-mini" href="'+esc(official)+'" target="_blank" rel="noopener noreferrer">↗ Resmî ilanı aç</a>';
  else if(direct)source='<a class="source-mini" href="'+esc(direct)+'" target="_blank" rel="noopener noreferrer">↗ Kaynak sayfasını aç</a>';
  else source='<span class="source-mini muted">Kaynak bağlantısı bulunamadı</span>';

  const extra=[['KPSS yılı',r.kpss_year],['Ehliyet',r.driving_license],['Cinsiyet',r.gender]].filter(x=>x[1]).map(x=>'<span class="decision-badge"><b>'+esc(x[0])+'</b> '+esc(list(x[1]))+'</span>').join('');
  const badges=[['KPSS',kpss],['Asgari KPSS',minScore],['Eğitim',edu],['Başvuru',period],['İkamet',residency],['Yaş',age]].filter(x=>x[1]&&!['Belirtilmemiş','İlanda belirtilmemiş','Tarih belirtilmemiş'].includes(String(x[1]).trim()));
  const actions='<button type="button" class="icon-action favorite-action" data-favorite="'+esc(j.id)+'" aria-label="Favorilere ekle" title="Favorilere ekle">☆ <span>Kaydet</span></button><button type="button" class="share-action" data-share-title="'+esc(j.title||'Kamu ilanı')+'" data-share-url="'+esc(location.origin+url)+'" title="Paylaş">↗ <span>Paylaş</span></button><button type="button" class="compare-action" data-compare="'+esc(j.id)+'" aria-pressed="false">Karşılaştır</button><a class="text-link" href="'+url+'">İlan detayları <span aria-hidden="true">→</span></a>'+source;
  const end=j.application_end_date||j.deadline;let deadlineText='Son başvuru: '+date(end),deadlineClass='neutral';if(end){const d=new Date(String(end).slice(0,10)+'T12:00:00+03:00'),now=new Date(new Date().toLocaleString('en-US',{timeZone:'Europe/Istanbul'}));now.setHours(0,0,0,0);const days=Math.ceil((d-now)/86400000);if(!isNaN(days)){deadlineText=days<0?'Başvuru süresi dolmuş':days===0?'Bugün son gün':days===1?'1 gün kaldı':days+' gün kaldı';deadlineClass=days>=0&&days<=2?'urgent':''}}
  let cityLabel=j.city||'';if(/^(belirtilmemiş|belirtilmemis|ilanda belirtilmemiş|türkiye geneli)$/i.test(String(cityLabel).trim()))cityLabel='';
  if(!cityLabel){const m=sourceText.match(/(?:görev|çalışma|istihdam)\s+yeri\s*[:：-]\s*([^.;\n]{2,70})/i);if(m)cityLabel=m[1].trim();else{const m2=sourceText.match(/\b(Ankara|İstanbul|İzmir|Bursa|Antalya|Konya|Adana|Mersin|Eskişehir|Samsun|Trabzon|Erzurum|Kayseri|Gaziantep|Kocaeli|Sakarya|Aydın|Balıkesir|Muğla|Denizli)\s+ilinde\s+(?:görev|çalış|istihdam)/i);if(m2)cityLabel=m2[1]}}
  const institutionTypeHtml=institutionType?'<span class="institution-type-label">'+esc(institutionType)+'</span>':'';
  const deadlineMarkup=end?'<strong class="deadline">'+esc(deadlineText)+'</strong><div class="deadline-badge '+deadlineClass+'">'+esc(deadlineText)+'</div>':'<strong class="deadline">Son başvuru tarihi kaynakta yok</strong>';
  return '<article class="job-card" data-job data-id="'+esc(j.id)+'"><div class="job-card-top"><span class="pill">'+esc(kind)+'</span>'+posted+'</div><h3><a href="'+url+'">'+esc(title)+'</a></h3><div class="institution" title="'+esc(institution)+'">'+esc(institution)+'</div><div class="institution-kind">'+institutionTypeHtml+'<span class="source-trust">'+(official?'Resmî kurum sayfası doğrulandı':(hasSource?'Kaynak bağlantısı mevcut · resmîliği doğrulanmadı':'Kaynak bağlantısı eksik'))+'</span></div>'+(institutionType==='Şirket tüzel kişiliği'?'<p class="company-note">Şirket tüzel kişiliği: işveren statüsünü resmî duyurudan kontrol edin.</p>':'')+'<div class="job-meta">'+(cityLabel?'<span>⌖ '+esc(cityLabel)+'</span>':'')+(j.vacancy_count!=null?'<span>Kontenjan: '+esc(vacancy)+'</span>':'')+'</div><div class="decision-badges" aria-label="Kaynakta belirtilen başvuru koşulları">'+badges.map((x,i)=>'<span class="decision-badge'+(i===0&&kpss!=='Belirtilmemiş'?' known':'')+'"><b>'+esc(x[0])+'</b> '+esc(list(x[1]))+'</span>').join('')+extra+'</div><div class="job-card-bottom"><div>'+deadlineMarkup+'</div><div class="job-actions">'+actions+'</div></div></article>';
 }
 const isLive=j=>{const status=fold([j.status,j.publication_status,j.state].filter(Boolean).join(' '));if(/expired|inactive|cancelled|canceled|pasif|iptal|kaldirildi|yayindan kaldirildi/.test(status))return false;const end=j.application_end_date||j.deadline;if(!end)return true;const day=String(end).slice(0,10),d=new Date(day+'T23:59:59+03:00');if(isNaN(d)||d.getTime()<Date.now())return false;if(day===new Intl.DateTimeFormat('sv-SE',{timeZone:'Europe/Istanbul'}).format(new Date())){let time=j.application_end_time||j.deadline_time||j.closing_time||j.last_application_time||'';const source=[j.description,j.ai_readable_content,j.requirements,j.application_method,j.application_text,j.full_text,j.source_text,JSON.stringify(j.ai_evidence||[]),JSON.stringify(j.eligibility_rules||{})].filter(Boolean).join(' ');if(!time){const m=source.match(/(?:son başvuru|başvuru)[^\n]{0,100}?(?:saat\s*)?([01]?\d|2[0-3])[:.]([0-5]\d)/i);if(m)time=m[1]+':'+m[2]}const m=String(time).match(/([01]?\d|2[0-3])[:.]([0-5]\d)/);if(m){const now=new Date(new Date().toLocaleString('en-US',{timeZone:'Europe/Istanbul'}));if(now.getHours()*60+now.getMinutes()>=Number(m[1])*60+Number(m[2]))return false}}return true};
const dedupe=data=>{const seen=new Set();return data.filter(j=>{let url='';try{const u=new URL(j.source_url||'');if(u.protocol==='https:'&&!(u.hostname==='memurobotu.com'&&u.pathname.replace(/\\/$/,'')==='/ilanlar/tumu'))url=u.href}catch(e){}const key=url?'source:'+url:[fold(cleanTitle(j.title)),fold(j.institution),fold(j.city),String(j.application_end_date||j.deadline||''),String(j.vacancy_count??'')].join('|');if(seen.has(key))return false;seen.add(key);return true})};
const updateEducation=data=>{const target=document.querySelector('[data-live-education-rows]');if(!target)return;const counts={'Lise':0,'Ön lisans':0,'Lisans':0,'Belirtilmemiş':0};data.forEach(j=>{const r=j.eligibility_rules&&typeof j.eligibility_rules==='object'?j.eligibility_rules:{};const pos=Array.isArray(r.position_details)?r.position_details:[];const raw=[r.education_levels,j.education_levels,...pos.map(p=>p.education_levels||p.education||'')].flat().filter(Boolean).join(' ').toLocaleLowerCase('tr-TR');const scores=[...(Array.isArray(r.kpss_score_types)?r.kpss_score_types:[]),...(Array.isArray(j.kpss_score_types)?j.kpss_score_types:[])].map(x=>String(x).toUpperCase());const text=[raw,j.title,j.description,j.ai_readable_content,j.requirements].filter(Boolean).join(' ').toLocaleLowerCase('tr-TR');const noAssociate=raw.replace(/ön\s*lisans|on\s*lisans|önlisans|onlisans/g,'');const textNoAssociate=text.replace(/ön\s*lisans|on\s*lisans|önlisans|onlisans/g,'');const found=new Set();if(/lise|ortaöğretim|ortaogretim/.test(raw)||/lise mezunu|ortaöğretim|ortaogretim/.test(text)||scores.includes('P94'))found.add('Lise');if(/ön\s*lisans|on\s*lisans|önlisans|onlisans/.test(raw)||/ön\s*lisans|on\s*lisans|önlisans|onlisans/.test(text)||scores.includes('P93'))found.add('Ön lisans');if(/lisans/.test(noAssociate)||/lisans mezunu|lisans programı|lisans programi/.test(textNoAssociate)||scores.includes('P3'))found.add('Lisans');if(found.size)found.forEach(k=>counts[k]++);else counts['Belirtilmemiş']++});const total=data.length||1;target.innerHTML=Object.entries(counts).filter(([k,v])=>v>0).map(([k,v])=>'<div class="career-bar-row"><span>'+esc(k)+'</span><div class="career-bar" role="img" aria-label="'+Math.round(v/total*100)+'%"><i style="width:'+Math.round(v/total*100)+'%"></i></div><b>'+v+'</b><small class="career-bar-percent">'+Math.round(v/total*100)+'%</small></div>').join('')};
const todayCount=data.filter(j=>publicationDay(j)===todayKey).length;
paginateHome();refresh();setInterval(refresh,20000);document.addEventListener('visibilitychange',()=>{if(!document.hidden)refresh()});
})();
</script>
""";
    live_news_script = r"""
<script>
(function(){
 const api="https://kamupusula-api.onrender.com/news?limit=100";
 const esc=v=>String(v==null?"":v).replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
 const date=v=>{if(!v)return "";const d=new Date(v);return isNaN(d)?"":d.toLocaleDateString("tr-TR")};
 const card=n=>'<article class="news-card">'+(n.image_url?'<img src="'+esc(n.image_url)+'" alt="" loading="lazy">':"")+'<div class="news-card-body"><div class="news-meta">'+(n.is_breaking?'<b class="news-breaking-label">SON DAKİKA</b>':"")+'<span>'+esc(n.category||"Haber")+'</span><time>'+date(n.published_at)+'</time></div><h3>'+esc(n.title)+'</h3><p>'+esc(n.summary||String(n.body||"").slice(0,190))+'</p><a href="/haberler/?slug='+encodeURIComponent(n.slug)+'">Haberi oku →</a></div></article>';
 async function refresh(){try{const r=await fetch(api,{cache:"no-store"});if(!r.ok)return;const raw=await r.json();const seen=new Set();const items=(Array.isArray(raw)?raw:[]).filter(x=>{const key=String(x.slug||x.title||"").trim().toLocaleLowerCase("tr-TR").replace(/\s+/g," ");if(!key||seen.has(key))return false;seen.add(key);return true});const grid=document.getElementById("home-news-grid"),ticker=document.getElementById("home-breaking-news");if(grid)grid.innerHTML=items.slice(0,3).map(card).join("")||'<div class="news-empty">Henüz haber yayımlanmadı.</div>';if(ticker)ticker.innerHTML=items.filter(x=>x.is_breaking).map(x=>'<a href="/haberler/?slug='+encodeURIComponent(x.slug)+'">'+esc(x.title)+'</a>').join("　 ·　 ")||"Güncel son dakika haberi bulunmuyor."}catch(e){}}
 refresh();setInterval(refresh,60000);
})();
</script>
""";
    home_page = home_page.replace("</body>", live_home_script + live_news_script + "</body>")
    (OUT/"index.html").write_text(home_page,encoding="utf-8")
    # Main searchable directory: server-rendered cards, not JS-only content.
    cards = []
    for j in jobs:
        search = " ".join(str(j.get(k) or "") for k in ("title","institution","description","city","recruitment_type","institution_type","positions")).casefold()
        cards.append(job_card(j))
    listing_body = page_hero("Güncel kamu personel ilanları","Memur, sözleşmeli personel, işçi ve diğer kamu personel alımlarını arayın. İlan ayrıntılarını ve resmî başvuru kaynağını kontrol edin.","/ilanlar/","İlanlar")
    listing_body += home_map_compass
    listing_body += f'''<main class="container"><div class="listing-page-grid"><div><form class="listing-filters filter-sheet" id="listing-search"><button type="button" class="filter-sheet-toggle" data-filter-toggle aria-expanded="false" aria-controls="listing-filter-fields">Filtreleri aç <span aria-hidden="true">⌃</span></button><div id="listing-filter-fields"><div class="filter-row"><input name="q" list="institution-options" placeholder="Kurum veya pozisyon ara..." aria-label="Kurum veya pozisyon ara"><datalist id="institution-options">{institution_options}</datalist><input name="city" list="city-options" placeholder="Tüm şehirler veya Belirtilmemiş" aria-label="Şehir"><datalist id="city-options">{city_options}</datalist><select name="kind" aria-label="Alım türü"><option value="">Tüm alım türleri</option>{''.join(f'<option value="{esc(slugify(k))}">{esc(k)}</option>' for k,n in kinds.most_common())}</select><select name="education" aria-label="Öğrenim düzeyi"><option value="">Tüm öğrenim düzeyleri</option><option value="lise">Lise / Ortaöğretim</option><option value="on lisans">Ön lisans</option><option value="lisans">Lisans</option><option value="belirtilmemis">Öğrenim belirtilmemiş</option></select><select name="kpss" aria-label="KPSS puan türü"><option value="">Tüm KPSS türleri</option><option value="p94">P94</option><option value="p93">P93</option><option value="p3">P3</option><option value="belirtilmemis">KPSS bilgisi belirtilmemiş</option><option value="kpss siz">KPSS'siz</option></select><select name="min_kpss" aria-label="Asgari KPSS puanı"><option value="">Asgari puan: tümü</option><option value="50">50 ve üzeri</option><option value="60">60 ve üzeri</option><option value="70">70 ve üzeri</option><option value="80">80 ve üzeri</option><option value="90">90 ve üzeri</option></select><button type="submit">Filtrele</button></div><div class="filter-extra"><label>Sırala <select name="sort"><option value="newest">En yeni</option><option value="deadline">Son tarihi yaklaşan</option><option value="vacancy">En çok kontenjan</option></select></label><button type="button" id="nearby-button">{icon_svg("map-pin")} Bana yakın</button><button type="button" id="save-alert" class="alert-button">{icon_svg("bookmark")} Bu filtre için ilan alarmı kur</button><a class="text-link" href="/ilanlar/?favorites=1">{icon_svg("bookmark")} Kaydedilen ilanlarım</a><span class="muted small">Alarm, bu tarayıcıda bildirim izniyle ve siteyi ziyaret ettiğinizde çalışır.</span></div></div></form><section class="fit-mode-panel" id="fit-mode-panel"><div class="fit-mode-heading"><div><span class="widget-kicker">KİŞİSEL İLAN EŞLEŞTİRME</span><h2>Sana uygun ilanları bul</h2><p>Eğitimini, KPSS puan türünü ve şehrini seç. Eksik bilgi içeren ilanları ayrıca gösterelim.</p></div><button type="button" class="fit-mode-toggle" data-fit-toggle aria-pressed="false">Sana uygun modunu aç</button></div><div class="fit-profile-fields"><label>Öğrenim düzeyin<select id="fit-education"><option value="">Seçiniz</option><option value="lise">Lise / Ortaöğretim</option><option value="on lisans">Ön lisans</option><option value="lisans">Lisans</option></select></label><label>KPSS puan türün<select id="fit-kpss"><option value="">Seçiniz</option><option value="p94">KPSS P94</option><option value="p93">KPSS P93</option><option value="p3">KPSS P3</option><option value="kpsssiz">KPSS'siz ilanları da göster</option></select></label><label>Şehrin<select id="fit-city"><option value="">Tüm şehirler</option>{province_options}</select></label></div><div class="fit-groups" hidden><section class="fit-group fit-good"><h3>Uygun</h3><div data-fit-results="good"></div></section><section class="fit-group fit-unknown"><h3>Şartı belirsiz</h3><div data-fit-results="unknown"></div></section><section class="fit-group fit-bad"><h3>Uygun değil</h3><div data-fit-results="bad"></div></section></div></section><p class="results-label" id="result-count">{len(jobs)} ilan listeleniyor</p><div class="job-grid" style="grid-template-columns:1fr">{''.join(cards) or '<div class="empty"><strong>Henüz yayındaki ilan bulunmuyor.</strong>Yeni duyurular eklendiğinde burada gösterilecektir.</div>'}</div></div><aside class="side-stack"><div class="side-card"><h3>İlanı nasıl değerlendirmelisin?</h3><p>Öğrenim düzeyi, bölüm, KPSS puan türü, özel şartlar, başvuru belgeleri ve son tarihi birlikte kontrol edin.</p><a class="text-link" href="/kpss-rehberi/">KPSS rehberini oku →</a></div><div class="side-card"><h3>Başvuru güvenliği</h3><p>Başvurularınızı yalnızca resmî kurum sistemlerinde tamamlayın. KamuPusula sizden ödeme almaz.</p><a class="text-link" href="/ilan-dogrulama/">İlan doğrulama ilkeleri →</a></div></aside></div></main>'''
    listing_page = shell(f"Güncel Kamu Personel İlanları ({len(jobs)}) | KamuPusula","Güncel memur, kamu işçisi ve sözleşmeli personel alımlarını şehir, kurum ve alım türüne göre arayın.","/ilanlar/",listing_body,"ilanlar","noindex,follow",ads_enabled=False)
    live_listing_js = (ROOT/"live-listing-cards.js").read_text(encoding="utf-8")
    live_listing_script = f'<script data-api="{esc(CLIENT_API)}">{live_listing_js}</script>'
    listing_page = listing_page.replace("</body>",live_listing_script+"</body>",1)
    (OUT/"ilanlar/index.html").parent.mkdir(parents=True,exist_ok=True)
    (OUT/"ilanlar/index.html").write_text(listing_page,encoding="utf-8")

    # Detail pages: each URL has its own title, canonical, readable content and source.
    indexed_urls = ["/"]
    news_path = "/haberler/"
    news_inner = '<div class="news-listing-intro"><p>Kamu personel alımları, KPSS, eğitim ve kamu gündeminden haberler.</p></div><div class="breaking-news-strip"><b>SON DAKİKA</b><div id="news-breaking-live">' + (breaking_links or "Güncel son dakika haberi bulunmuyor.") + '</div></div><div class="news-home-grid" id="news-list-live">' + (news_cards_all or news_empty) + '</div><article id="news-detail-live" class="news-detail-live" hidden></article>'
    make_content_page(news_path,"Son Dakika Haberleri ve Kamu Gündemi","Kamu personel alımı, KPSS, eğitim ve kamu gündeminden son dakika haberleri.","haberler",news_inner,crumb="Haberler",schema={"@context":"https://schema.org","@type":"CollectionPage","name":"KamuPusula Haberler","description":"Kamu personel alımı, KPSS ve kamu gündeminden son dakika haberleri.","url":BASE+news_path,"inLanguage":"tr-TR"})
    news_file = OUT / "haberler" / "index.html"
    news_live_script = r"""
<script>
(function(){
 const API="/news";
 const esc=v=>String(v==null?"":v).replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
 const date=v=>{if(!v)return "";const d=new Date(v);return isNaN(d)?"":d.toLocaleString("tr-TR",{dateStyle:"medium",timeStyle:"short"})};
 const card=n=>'<article class="news-card">'+(n.image_url?'<img src="'+esc(n.image_url)+'" alt="" loading="lazy">':"")+'<div class="news-card-body"><div class="news-meta">'+(n.is_breaking?'<b class="news-breaking-label">SON DAKİKA</b>':"")+'<span>'+esc(n.category||"Haber")+'</span><time>'+date(n.published_at)+'</time></div><h2>'+esc(n.title)+'</h2><p>'+esc(n.summary||String(n.body||"").slice(0,220))+'</p><a href="/haberler/?slug='+encodeURIComponent(n.slug)+'">Haberi oku →</a></div></article>';
 async function load(){const slug=new URLSearchParams(location.search).get("slug");try{if(slug){const r=await fetch(API+"/"+encodeURIComponent(slug));if(!r.ok)throw Error("Haber bulunamadı");const n=await r.json();const list=document.getElementById("news-list-live"),detail=document.getElementById("news-detail-live");if(list)list.hidden=true;if(detail){detail.hidden=false;detail.innerHTML='<a href="/haberler/">← Tüm haberlere dön</a><div class="news-meta">'+(n.is_breaking?'<b class="news-breaking-label">SON DAKİKA</b>':"")+'<span>'+esc(n.category||"Haber")+'</span> · '+date(n.published_at)+'</div><h1>'+esc(n.title)+'</h1>'+(n.summary?'<p class="news-detail-summary">'+esc(n.summary)+'</p>':"")+(n.image_url?'<img src="'+esc(n.image_url)+'" alt="">':"")+'<div class="news-detail-body">'+esc(n.body).replace(/\n/g,"<br>")+'</div>'+(n.source_url?'<p><a target="_blank" rel="noopener noreferrer" href="'+esc(n.source_url)+'">Haber kaynağını aç ↗</a></p>':"")};document.title=n.title+" | KamuPusula Haberler";return}
 const r=await fetch(API+"?limit=100",{cache:"no-store"});if(!r.ok)throw Error("Haber servisi yanıt vermedi");const items=await r.json();const list=document.getElementById("news-list-live"),ticker=document.getElementById("news-breaking-live");if(list)list.innerHTML=items.map(card).join("")||'<div class="news-empty">Henüz haber yayımlanmadı.</div>';if(ticker)ticker.innerHTML=items.filter(x=>x.is_breaking).map(x=>'<a href="/haberler/?slug='+encodeURIComponent(x.slug)+'">'+esc(x.title)+'</a>').join("　 ·　 ")||"Güncel son dakika haberi bulunmuyor."
 }catch(e){const list=document.getElementById("news-list-live");if(list)list.innerHTML='<div class="news-empty">'+esc(e.message)+'</div>'}}
 load();
})();
</script>
"""
    news_file = OUT / "haberler" / "index.html"
    news_html = news_file.read_text(encoding="utf-8")
    news_file.write_text(news_html.replace("</body>",news_live_script+"</body>"),encoding="utf-8")
    indexed_urls.append(news_path)
    url_lastmod = {}
    detail_count = 0
    live_detail_js = (ROOT/"live-detail.js").read_text(encoding="utf-8")
    for j in jobs:
        jid = int(j.get("id"))
        path = job_url(j)
        title = clean_job_title(j.get("title"))
        title = re.split(r"\s+(?=Bölüm\s*[:：])", title, maxsplit=1, flags=re.I)[0].strip()
        title = re.sub(r"\s+", " ", title).strip(" -–—:;,.")
        seo_page_title = str(j.get("seo_title") or "").strip() or (title+" | "+str(j.get("institution") or "KamuPusula")+" | KamuPusula")
        seo_page_description = str(j.get("seo_description") or "").strip()
        seo_page_keywords = str(j.get("seo_keywords") or "").strip()
        institution = str(j.get("institution") or "Kurum bilgisi")
        original_desc = job_text(j)
        ai_summary = str(j.get("ai_readable_content") or "").strip()
        desc = original_desc.strip()
        summary = ai_summary or desc
        summary_heading = "İlanın kısa özeti" if ai_summary else "İlanın ayrıntıları"
        summary_kicker = "KAMUPUSULA AKILLI ÖZET" if ai_summary else "KAYNAK SAYFADAN ALINDI"
        summary_note = ("Bu bölüm otomatik hazırlanmış bilgilendirme özetidir. Kesin koşullar için orijinal ilan metnini ve kurum duyurusunu esas alın."
                        if ai_summary else "Kaynak sayfadaki ilan metni aktarılmıştır. Başvuru öncesinde kurumun resmî duyurusunu kontrol edin.")
        summary_markup = ('<section class="ai-summary-panel original-notice-panel" id="live-ai-summary-panel"><h2>İlanın ayrıntıları</h2><div class="ai-summary-body" id="live-ai-summary">' + paragraphs(desc) + '</div></section>') if desc else '<section class="ai-summary-panel original-notice-panel" id="live-ai-summary-panel"><h2>İlanın ayrıntıları</h2><div class="ai-summary-body" id="live-ai-summary"><p>Orijinal ilan açıklaması kaynak sayfadan alınamadı.</p></div></section>'
        original_markup = ""
        article = j.get("editorial_article") or {}
        if isinstance(article, str):
            try:
                article = json.loads(article)
            except (TypeError, ValueError):
                article = {}
        if isinstance(article, dict):
            editorial_blocks = []
            intro = str(article.get("intro") or "").strip()
            if intro:
                editorial_blocks.append("<p>" + esc(intro) + "</p>")
            for section in article.get("sections") or []:
                if not isinstance(section, dict):
                    continue
                heading = str(section.get("heading") or "").strip()
                paragraphs_list = section.get("paragraphs") or []
                if isinstance(paragraphs_list, str):
                    paragraphs_list = [paragraphs_list]
                section_html = []
                if heading:
                    section_html.append("<h3>" + esc(heading) + "</h3>")
                section_html.extend("<p>" + esc(str(value)) + "</p>"
                                    for value in paragraphs_list if str(value).strip())
                if section_html:
                    editorial_blocks.append("<div class='editorial-section'>" + "".join(section_html) + "</div>")
            if editorial_blocks:
                original_markup = ('<section class="editorial-article" id="ilan-analizi">'
                                   '<h2>İlan hakkında ayrıntılı rehber</h2>'
                                   + "".join(editorial_blocks) + '</section>')
        city = str(j.get("city") or "Türkiye geneli")
        kind = str(j.get("recruitment_type") or j.get("institution_type") or "Personel alımı")
        deadline = j.get("application_end_date") or j.get("deadline")
        source = safe_http_url(j.get("source_url"))
        source_name = str(j.get("source_name") or "Kaynak")
        all_source_links = j.get("source_links") if isinstance(j.get("source_links"), list) else []
        official_links = [x for x in all_source_links if isinstance(x,dict) and job_source_is_official(x.get("source_url"))]
        if official_links:
            source = safe_http_url(official_links[0].get("source_url")) or source
            source_name = str(official_links[0].get("source_name") or "Resmî kurum kaynağı")
        source_host = (urlparse(source).hostname or "").lower() if source else ""
        # Aggregator/source-index pages are not shown as source links on details.
        if source_host == "memurobotu.com" or source_host.endswith(".memurobotu.com") or source_host == "memuralim.com.tr" or source_host.endswith(".memuralim.com.tr"):
            source = ""
            source_name = ""
            source_host = ""
        secondary_source = source_host.endswith("memurobotu.com") or "ikincil" in fold(source_name)
        source_heading = "Yapay zekâ tarafından erişilip doğrulanan resmî kurum sayfaları" if official_links else ("İlanın kaynak sayfası (ikincil kaynak)" if secondary_source else ("Resmî kurum kaynağı" if job_source_is_official(source) else "Kaynak bağlantısı (resmîliği doğrulanmadı)"))
        source_action = "Resmî duyuruyu aç" if official_links or job_source_is_official(source) else ("Kaynak sayfasına git" if secondary_source else "Kaynak bağlantısına git")
        positions = j.get("positions") or []
        rules = j.get("eligibility_rules") or {}
        if isinstance(rules,str):
            try: rules=json.loads(rules)
            except Exception: rules={}
        license_value = rules.get("driving_license") or []
        license_label = ", ".join(map(str, license_value)) if isinstance(license_value, list) else str(license_value)
        facts = f'''<div class="detail-facts" id="live-detail-facts"><div class="fact"><span>Kurum</span><strong>{esc(institution)}</strong></div><div class="fact"><span>Kurum türü</span><strong>{esc(job_institution_type(j))}</strong></div><div class="fact"><span>Şehir</span><strong>{esc(city)}</strong></div><div class="fact"><span>Alım türü</span><strong>{esc(kind)}</strong></div><div class="fact"><span>Kontenjan</span><strong>{esc(job_vacancy_label(j))}</strong></div><div class="fact"><span>Öğrenim düzeyi</span><strong>{esc(job_education(j))}</strong></div><div class="fact"><span>Bölüm şartı</span><strong>{esc(job_department_label(j))}</strong></div><div class="fact"><span>KPSS puan türü</span><strong>{esc(job_kpss_label(j))}</strong></div><div class="fact"><span>{"Kadroya göre asgari KPSS" if isinstance(rules,dict) and rules.get("position_details") else "Asgari KPSS puanı"}</span><strong>{esc(job_kpss_min_score(j))}</strong></div><div class="fact"><span>KPSS yılı</span><strong>{esc(rules.get("kpss_year") or "Belirtilmemiş")}</strong></div><div class="fact"><span>Cinsiyet</span><strong>{esc(rules.get("gender") or "Belirtilmemiş")}</strong></div><div class="fact"><span>Ehliyet</span><strong>{esc(license_label or "Belirtilmemiş")}</strong></div><div class="fact"><span>İkamet şartı</span><strong>{esc(job_residency(j))}</strong></div><div class="fact"><span>Yaş şartı</span><strong>{esc(job_age_limit(j))}</strong></div><div class="fact"><span>Duyuru tarihi</span><strong>{date_label(j.get("announcement_start_date"))}</strong></div><div class="fact"><span>Başvuru başlangıcı</span><strong>{date_label(j.get("application_start_date"))}</strong></div><div class="fact"><span>Son başvuru</span><strong>{date_label(deadline)}</strong></div></div>'''
        position_details = rules.get("position_details") if isinstance(rules,dict) else []
        positions_html = ""
        position_rows = []
        def position_value(value):
            if isinstance(value, (list, tuple)):
                return ", ".join(str(part) for part in value if part)
            return value if value not in (None, "") else "Belirtilmemiş"
        for item in (position_details if isinstance(position_details, list) else []):
            if not isinstance(item, dict): continue
            title = item.get("position") or item.get("position_name") or item.get("title") or item.get("name") or "Pozisyon"
            position_rows.append("<tr><td>"+esc(title)+"</td><td>"+esc(item.get("vacancy_count") or item.get("vacancy") or item.get("quota") or item.get("count") or "Belirtilmemiş")+"</td><td>"+esc(position_value(item.get("education_levels") or item.get("required_education") or item.get("education")))+"</td><td>"+esc(position_value(item.get("exam_type") or item.get("kpss_score_types") or item.get("score_types")))+"</td><td>"+esc(item.get("kpss_min_score") or item.get("minimum_kpss_score") or item.get("minimum_score") or "Belirtilmemiş")+"</td><td>"+esc(position_value(item.get("duty") or item.get("duties") or item.get("description") or "—"))+"</td></tr>")
        if not position_rows:
            raw_positions = positions if isinstance(positions, list) else [positions] if positions else []
            for value in raw_positions:
                if isinstance(value, dict):
                    title = value.get("position") or value.get("position_name") or value.get("title") or value.get("name") or "Pozisyon"
                    count = value.get("vacancy_count") or value.get("vacancy") or value.get("quota") or value.get("count") or "Belirtilmemiş"
                    education = value.get("education_levels") or value.get("required_education") or value.get("education") or "Belirtilmemiş"
                    exam = value.get("exam_type") or value.get("kpss_score_types") or value.get("score_types") or "Belirtilmemiş"
                    duty = value.get("duty") or value.get("duties") or value.get("description") or "—"
                else:
                    title, count, education, exam, duty = value, "Belirtilmemiş", "Belirtilmemiş", "Belirtilmemiş", "—"
                position_score = (value.get("kpss_min_score") or value.get("minimum_kpss_score") or value.get("minimum_score") or "Belirtilmemiş") if isinstance(value, dict) else "Belirtilmemiş"
                position_rows.append("<tr><td>"+esc(title)+"</td><td>"+esc(count)+"</td><td>"+esc(position_value(education))+"</td><td>"+esc(position_value(exam))+"</td><td>"+esc(position_score)+"</td><td>"+esc(position_value(duty))+"</td></tr>")
        if position_rows:
            positions_html += '<h2>Pozisyon bilgileri</h2><div class="position-table-wrap"><table class="position-data-table"><thead><tr><th>Pozisyon / Unvan</th><th>Kontenjan</th><th>Öğrenim</th><th>Sınav / KPSS</th><th>Asgari KPSS puanı</th><th>Görev tanımı</th></tr></thead><tbody>'+"".join(position_rows)+'</tbody></table></div>'
        departments = rules.get("departments") or j.get("departments") or []
        if isinstance(departments, str): departments = [x.strip() for x in re.split(r"[,;/|]", departments) if x.strip()]
        department_conditions = rules.get("department_conditions") or rules.get("department_requirements") or rules.get("department_requirement") or rules.get("department_condition") or []
        if isinstance(department_conditions, str): department_conditions = [department_conditions]
        department_rows = []
        for index, department in enumerate(departments if isinstance(departments, list) else []):
            condition = department_conditions[index] if isinstance(department_conditions, list) and index < len(department_conditions) else ""
            department_rows.append("<tr><td>"+esc(department)+"</td><td>"+esc(condition or rules.get("education_levels") or "İlanda ayrıca belirtilmemiş")+"</td></tr>")
        if not department_rows and department_conditions:
            for condition in (department_conditions if isinstance(department_conditions, list) else []):
                department_rows.append("<tr><td>Belirtilen bölüm şartı</td><td>"+esc(condition)+"</td></tr>")
        for item in (position_details if isinstance(position_details, list) else []):
            if not isinstance(item, dict): continue
            condition = item.get("preferences") or item.get("other_conditions")
            if condition:
                department_rows.append("<tr><td>"+esc(item.get("title") or item.get("position") or "Pozisyon için bölüm şartı")+"</td><td>"+esc(condition)+"</td></tr>")
        if department_rows:
            positions_html += '<h2>Bölüm şartları</h2><div class="position-table-wrap"><table class="position-data-table"><thead><tr><th>Bölüm / Program</th><th>Aranan şart</th></tr></thead><tbody>'+"".join(department_rows)+'</tbody></table></div>'
        rules_html = ""
        if isinstance(rules,dict) and rules:
            bits=[]
            labels=[("education_levels","Öğrenim düzeyi"),("departments","Bölüm"),("kpss_score_types","KPSS puan türü"),
                ("kpss_min_score","Asgari KPSS puanı"),("kpss_year","KPSS yılı"),("age_min","En az yaş"),
                ("age_max","En fazla yaş"),("age_as_of","Yaşın hesaplanacağı tarih"),("gender","Cinsiyet"),
                ("driving_license","Ehliyet"),("residency_requirement","İkamet şartı"),("exam_type","Sınav türü"),
                ("experience","Deneyim"),("military_status","Askerlik"),("application_place","Başvuru yeri"),
                ("application_method_detail","Başvuru yöntemi"),("contact_info","İletişim")]
            for key,label in labels:
                val=rules.get(key)
                if val not in (None,"",[]):
                    bits.append("<li><b>"+label+":</b> "+esc(", ".join(map(str,val)) if isinstance(val,list) else val)+"</li>")
            for key,label in (("special_conditions","Özel şartlar"),("required_documents","Gerekli belgeler"),
                              ("application_steps","Başvuru adımları"),("language_requirements","Yabancı dil şartı"),
                              ("other_conditions","Diğer koşullar")):
                vals=rules.get(key)
                if isinstance(vals,list) and vals:
                    bits.append("<li><b>"+label+":</b> "+esc("; ".join(map(str,vals)))+"</li>")
            if bits: rules_html='<h2 id="live-rules-heading">Yapılandırılmış başvuru koşulları</h2><ul id="live-rules-list">'+"".join(bits)+"</ul><p>Bu alanlar resmî duyuru metninden yapılandırılmıştır. İlanın bütün özel şartları için resmî metni okuyun.</p>"
        application = str(j.get("application_method") or "").strip()
        application_url = safe_http_url(application) if job_source_is_official(application) else ""
        application_markup = ('<h2>Resmî başvuru sistemi</h2><p><a class="button-primary" href="'+esc(application_url)+'" target="_blank" rel="noopener noreferrer">Resmî başvuru sayfasına git →</a></p>') if application_url else (('<h2>Başvuru yöntemi</h2>'+paragraphs(application)) if application else '<p>Doğrudan resmî başvuru bağlantısı doğrulanamadı. Başvuru için ilgili kurumun kendi resmî duyurusunu kullanın.</p>')
        application_markup = '<div id="live-application-method">'+application_markup+'</div>'
        pdf = safe_http_url(j.get("pdf_url"))
        source_items = official_links[:8]
        source_list_html = "".join('<li><a href="'+esc(safe_http_url(x.get("source_url")) or "")+'" target="_blank" rel="noopener noreferrer">'+esc(x.get("source_name") or "Resmî kurum sayfası")+'</a></li>' for x in source_items if safe_http_url(x.get("source_url")))
        source_box_markup = (f'<div class="source-box"><strong>Resmî kurum kaynakları</strong><p>Bu ilanla ilişkilendirilmiş resmî kurum bağlantıları aşağıda listelenmiştir. Başvuru yapmadan önce güncel duyuruyu kurumun kendi sitesinde kontrol edin.</p><ul id="live-official-source-list">{source_list_html}</ul></div>') if source_items else '<div class="source-box"><strong>Resmî kaynak bağlantısı henüz doğrulanamadı</strong><p>Bu ilan için doğrudan resmî kurum duyurusu bağlantısı sistemde bulunamadı. İlan bilgileri yalnızca keşif amacıyla sunulur. Başvuru yapmadan önce ilgili kurumun kendi resmî internet sitesindeki güncel duyuruyu bulun ve doğrulayın.</p></div>'
        evidence = j.get("ai_evidence") if isinstance(j.get("ai_evidence"),list) else []
        evidence_items = []
        for item in evidence[:10]:
            if not isinstance(item,dict): continue
            evidence_url = safe_http_url(item.get("source_url"))
            if evidence_url:
                evidence_items.append('<li><q>'+esc(item.get("quote") or "")+'</q> <a href="'+esc(evidence_url)+'" target="_blank" rel="noopener noreferrer">Kaynağı aç</a></li>')
        evidence_markup = ('<details class="ai-evidence" id="live-ai-evidence"><summary>Yapay zekâ özetinin dayandığı kaynak alıntıları ('+str(len(evidence_items))+')</summary><ul>'+"".join(evidence_items)+'</ul></details>') if evidence_items else ''
        evidence_markup = evidence_markup or '<div id="live-ai-evidence"></div>'
        positions_html = '<div id="live-position-section">'+positions_html+'</div>'
        rules_html = '<div id="live-rules">'+rules_html+'</div>'
        source_box_markup = '<div id="live-source-box">'+source_box_markup+'</div>'
        pdf_markup = (f'<p class="detail-pdf-link"><a class="text-link" href="{esc(pdf)}" target="_blank" rel="noopener noreferrer">{icon_svg("file-text")} İlan PDF dosyasını aç</a></p>') if pdf and pdf != source else ''
        detail = f'''<section class="page-hero"><div class="container"><div class="breadcrumbs"><a href="/">Ana sayfa</a> › <a href="/ilanlar/">İlanlar</a> › İlan detayı</div><span class="pill">{esc(kind)}</span><h1 style="margin-top:12px">{esc(title)}</h1><p>{esc(institution)} · {esc(city)}</p></div></section>
        <main class="container"><div class="content-layout"><article class="detail-panel"><div class="detail-topline"><span class="muted small">Yayın: {esc(relative_date_label(j.get("announcement_start_date")))}</span></div><h2 class="detail-title">{esc(title)}</h2><div class="detail-institution">{esc(institution)}</div>{facts}
        <div class="detail-share-actions"><button type="button" class="icon-action favorite-action" data-favorite="{jid}" aria-label="Favorilere ekle" title="Favorilere ekle"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="m12 2.7 2.85 5.78 6.38.93-4.62 4.5 1.09 6.35L12 17.26l-5.7 3 1.09-6.35-4.62-4.5 6.38-.93L12 2.7Z" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round"/></svg><span>Kaydet</span></button><button type="button" class="share-action" data-share-title="{esc(title)}" data-share-url="{esc(BASE+path)}" aria-label="WhatsApp ile paylaş" title="WhatsApp ile paylaş"><svg viewBox="0 0 24 24" aria-hidden="true"><path fill="currentColor" d="M20.5 3.5A11.8 11.8 0 0 0 12.1 0C5.6 0 .3 5.3.3 11.8c0 2.1.5 4.1 1.6 5.9L.2 24l6.4-1.7a11.8 11.8 0 0 0 5.5 1.4h.1c6.5 0 11.8-5.3 11.8-11.8 0-3.2-1.2-6.2-3.5-8.4ZM12.1 21.7a9.8 9.8 0 0 1-5-1.4l-.4-.2-3.8 1 1-3.7-.2-.4a9.8 9.8 0 0 1-1.5-5.2c0-5.4 4.4-9.8 9.9-9.8a9.8 9.8 0 0 1 7 2.9 9.8 9.8 0 0 1 2.9 7c0 5.4-4.5 9.8-9.9 9.8Zm5.4-7.4c-.3-.1-1.8-.9-2-.9-.3-.1-.5-.2-.7.1-.2.3-.8 1-1 1.2-.1.2-.3.2-.6.1-.3-.2-1.3-.5-2.4-1.5-.9-.8-1.5-1.8-1.7-2.1-.2-.3 0-.5.1-.6l.5-.5c.1-.2.2-.3.3-.5.1-.2 0-.4 0-.5-.1-.2-.7-1.7-.9-2.2-.2-.6-.5-.5-.7-.5h-.6c-.2 0-.5.1-.8.4-.3.3-1 1-1 2.5s1.1 2.9 1.2 3.1c.2.2 2.1 3.2 5.1 4.5.7.3 1.3.5 1.7.6.7.2 1.4.2 1.9.1.6-.1 1.8-.7 2-1.4.3-.7.3-1.3.2-1.4-.1-.1-.3-.2-.6-.4Z"/></svg><span>WhatsApp</span></button><button type="button" class="reading-toggle" data-reading-toggle aria-label="Okuma modunu aç">Okuma</button><button type="button" class="reading-toggle" data-print-page>Yazdır</button></div>
        {summary_markup}{evidence_markup}{original_markup}{positions_html}<div id="live-source-cards"></div>{rules_html}
        {application_markup}
        {source_box_markup}
        {pdf_markup}
        <div class="notice">Önemli: Bu sayfa bilgilendirme amacıyla hazırlanmıştır. Kurum ilanı güncelleyebilir veya iptal edebilir. Başvuru yapmadan önce resmî duyuruyu yeniden kontrol edin. KamuPusula resmî kurum değildir.</div>
        </article><aside class="side-stack"><div class="side-card"><h3>Başvuruya geçmeden önce</h3><p>Mezuniyet, bölüm, KPSS puan türü ve yılı, özel şartlar, belgeler ve son başvuru saatini resmî duyurudan kontrol edin.</p>{(f'<a class="button-primary" href="{esc(source)}" target="_blank" rel="noopener noreferrer">{esc(source_action)} →</a>') if source else ''}</div><div class="side-card"><h3>İlgili sayfalar</h3><div class="side-links"><a href="/ilanlar/">Diğer güncel ilanlar →</a><a href="/kpss-rehberi/">KPSS puan türleri rehberi →</a><a href="/sss/">Sık sorulan sorular →</a></div></div></aside></div></main>'''
        schema = {"@context":"https://schema.org","@type":"WebPage","name":seo_page_title,"description":(seo_page_description or (desc[:300] if desc else title)),"url":BASE+path,"inLanguage":"tr-TR","breadcrumb":{"@type":"BreadcrumbList","itemListElement":[{"@type":"ListItem","position":1,"name":"Ana sayfa","item":BASE+"/"},{"@type":"ListItem","position":2,"name":"İlanlar","item":BASE+"/ilanlar/"},{"@type":"ListItem","position":3,"name":title,"item":BASE+path}]}}
        modified = job_modified_date(j)
        if modified:
            schema["dateModified"] = modified.isoformat()
        posting_schema = job_posting_schema(j, title, desc, institution, path, deadline)
        if posting_schema:
            if seo_page_description:
                posting_schema["description"] = paragraphs(seo_page_description)
            schema = {"@context":"https://schema.org","@graph":[schema,posting_schema]}
        detail = detail.replace('<div class="notice">Önemli:', application_checklist_markup() + '<div class="notice">Önemli:')
        default_seo_description=f"{institution} tarafından yayımlanan {title} ilanı. {city}, {kind}, son başvuru: {date_label(deadline)}. Resmî kaynak ve başvuru koşulları."
        page = shell(seo_page_title,seo_page_description or default_seo_description,path,detail,"ilanlar","index,follow" if job_indexable(j) else "noindex,follow",schema,ads_enabled=False)
        if seo_page_keywords:
            page=page.replace('<meta name="robots"', '<meta name="keywords" content="'+esc(seo_page_keywords)+'"><meta name="robots"',1)
        # The static page keeps crawlable fallback metadata, then refreshes SEO tags
        # from the live approved-listing API after the persistent AI queue completes.
        live_seo_script = f"""<script>(function(){{var api={json.dumps(CLIENT_API)},id={jid};fetch(api+'/listings/'+id,{{cache:'no-store'}}).then(function(r){{return r.ok?r.json():null}}).then(function(item){{if(!item)return;var set=function(selector,value){{if(!value)return;var node=document.querySelector(selector);if(node)node.setAttribute('content',value)}};if(item.seo_title)document.title=item.seo_title;set('meta[name="description"]',item.seo_description);set('meta[property="og:title"]',item.seo_title);set('meta[property="og:description"]',item.seo_description);set('meta[name="twitter:title"]',item.seo_title);set('meta[name="twitter:description"]',item.seo_description);if(item.seo_keywords){{var node=document.querySelector('meta[name="keywords"]');if(!node){{node=document.createElement('meta');node.name='keywords';document.head.appendChild(node)}}node.content=item.seo_keywords}}document.querySelectorAll('script[type="application/ld+json"]').forEach(function(node){{try{{var data=JSON.parse(node.textContent);var visit=function(value){{if(!value||typeof value!=='object')return;if(value['@type']==='WebPage'){{if(item.seo_title)value.name=item.seo_title;if(item.seo_description)value.description=item.seo_description}}if(value['@type']==='JobPosting'&&item.seo_description)value.description=item.seo_description;Object.keys(value).forEach(function(key){{if(key==='@graph'&&Array.isArray(value[key]))value[key].forEach(visit);else if(value[key]&&typeof value[key]==='object')visit(value[key])}})}};visit(data);node.textContent=JSON.stringify(data)}}catch(e){{}}}})}}).catch(function(){{}})}})();</script>"""
        page=page.replace("</head>",live_seo_script+"</head>",1)
        live_detail_script = f'<script data-api="{esc(CLIENT_API)}" data-listing-id="{jid}">{live_detail_js}</script>'
        page=page.replace("</body>",live_detail_script+"</body>",1)
        comments_script = f'<script defer src="/assets/comments.js" data-api="{esc(CLIENT_API)}" data-listing-id="{jid}"></script>'
        page=page.replace("</body>",comments_script+"</body>",1)
        dest=OUT/path.strip("/")/"index.html"
        dest.parent.mkdir(parents=True,exist_ok=True)
        dest.write_text(page,encoding="utf-8")
        detail_count += 1
        if job_indexable(j):
            indexed_urls.append(path)
            modified = job_modified_date(j)
            if modified:
                url_lastmod[path] = modified

    # A single live detail endpoint handles listings published after this static build.
    # Homepage cards refresh from the API every 20 seconds, so their details must not
    # depend on whether an individual static SEO page existed at build time.
    dynamic_detail_body = page_hero("İlan detayları", "İlanın güncel bilgileri ve resmî başvuru kaynakları.", "/ilan-detay/", "İlan detayı")
    dynamic_detail_body += '<main class="container"><article class="detail-panel" id="dynamic-detail"><p>İlan bilgileri yükleniyor…</p></article></main>'
    dynamic_detail_page = shell("İlan detayları | KamuPusula", "Kamu personel ilanı ayrıntıları ve resmî başvuru bağlantıları.", "/ilan-detay/", dynamic_detail_body, "ilanlar", "noindex,follow", ads_enabled=False)
    # Tek görüntüleme sistemi: tüm ilan detaylarını dynamic-detail.js oluşturur.
    # Ayrı inline fallback renderer kaldırıldı; hata durumunda aynı renderer kendi
    # hata mesajını ve yeniden deneme kontrolünü gösterir.
    dynamic_detail_page = dynamic_detail_page.replace(
        "</body>",
        '<script defer src="/assets/dynamic-detail.js?v=20261210-11" data-api="'+esc(CLIENT_API)+'"></script><script defer src="/assets/comments.js" data-api="'+esc(CLIENT_API)+'"></script></body>',
        1,
    )
    (OUT/"ilan-detay"/"index.html").parent.mkdir(parents=True, exist_ok=True)
    (OUT/"ilan-detay"/"index.html").write_text(dynamic_detail_page, encoding="utf-8")

    # City landing pages only when they contain enough live listings to be useful.
    city_groups=defaultdict(list)
    for j in jobs:
        c=job_city_label(j).strip()
        if c and fold(c) not in ("turkiye","turkiye geneli","genel","belirtilmemis","ilanda belirtilmemis"):
            city_groups[c].append(j)
    city_pages=[]
    for city, group in city_groups.items():
        path="/sehir/"+slugify(city)+"/"
        cards_html="".join(job_card(j) for j in group)
        content=page_hero(city+" kamu personel ilanları",f"{city} için yayındaki kamu personel alım duyuruları. İlanların resmî başvuru şartlarını ve tarihlerini kurum kaynaklarından doğrulayın.",path,"Şehirler")
        content+=f'<main class="container"><section class="section"><div class="section-heading"><div><h2>{esc(city)} için yayındaki ilanlar</h2><p>{len(group)} ilan listeleniyor.</p></div><a class="section-link" href="/ilanlar/">Tüm ilanlar →</a></div><div class="job-grid">{cards_html}</div></section></main>'
        (OUT/path.strip("/")/"index.html").parent.mkdir(parents=True,exist_ok=True)
        (OUT/path.strip("/")/"index.html").write_text(shell(f"{city} Kamu Personel İlanları | KamuPusula",f"{city} ilindeki güncel memur, sözleşmeli personel ve kamu personel alım ilanları.",path,content,"ilanlar","noindex,follow",ads_enabled=False),encoding="utf-8")
        # Auto-generated city listings remain visitor-accessible but are not
        # indexed until a genuinely local editorial guide is written.
        city_pages.append(path)
        city_modified = [job_modified_date(j) for j in group]
        city_modified = [d for d in city_modified if d]
        if city_modified:
            url_lastmod[path] = max(city_modified)

    # Evergreen trust and help pages.
    about = """<h2>KamuPusula nedir?</h2><p>KamuPusula, kamu personel alım duyurularını adayların daha kolay bulmasına ve ilan koşullarını anlamasına yardımcı olan bağımsız bir bilgilendirme platformudur. Otomatik ilan toplama sistemimizin tek kaynağı <a href="https://kariyerkapisi.gov.tr/isealim" target="_blank" rel="noopener noreferrer">Kariyer Kapısı Kamu İşe Alım</a> platformudur.</p>
<h2>Ne sunuyoruz?</h2><ul><li>Kariyer Kapısı'nda herkese açık ilanların başlık, kurum, tarih ve pozisyon bilgilerini keşfetme.</li><li>İlan metninde yer alan koşulların okunmasını kolaylaştıran yapılandırılmış alanlar.</li><li>KPSS, öğrenim, bölüm, kontenjan ve başvuru takvimi gibi bilgileri adayın resmî metinde kontrol edebilmesi için yardımcı rehberler.</li><li>İlanı yayımlayan resmî sayfaya doğrudan bağlantı.</li></ul>
<h2>Bilgileri nasıl topluyoruz?</h2><p>Platform, Kariyer Kapısı'nın herkese açık ilan listesi, ilan metni ve pozisyon ayrıntısı servislerinden veri alır. Aday girişi, e-Devlet hesabı, özel başvuru bilgisi veya kimlik doğrulama verisi alınmaz. Otomatik ayrıştırma; ilan metnindeki başlık, tarih, pozisyon, kontenjan veya şehir gibi alanları bulmaya çalışır. Kaynakta bulunmayan bilgiler tahmin edilmez; ayrıntı servisi okunamayan kayıtlar eksik olarak işaretlenir.</p>
<h2>Yönetici incelemesi ve güncellik</h2><p>Yeni bulunan ilanlar otomatik olarak herkese açık yayına alınmaz; önce yönetici inceleme kuyruğuna eklenir. Kaynak metni ile uyuşmayan, eksik veya güncelliğini yitirmiş bilgiler kontrol edilerek düzeltilir ya da yayından kaldırılır. Kurumlar ilanlarını değiştirebilir, uzatabilir veya iptal edebilir. Başvuru yapmadan hemen önce Kariyer Kapısı'ndaki güncel ilan metnini ve eklerini yeniden kontrol edin.</p>
<h2>Resmî kurum değiliz</h2><p>KamuPusula herhangi bir bakanlık, kamu kurumu, belediye, üniversite veya Kariyer Kapısı birimi değildir. Resmî ortaklık veya onay ilişkisi olduğu izlenimini vermeyiz. Kurum adları ve bağlantıları yalnızca duyurunun kaynağını tanımlamak amacıyla kullanılır.</p>
<h2>Ücretsiz keşif ve güvenlik</h2><p>KamuPusula başvuru ücreti toplamaz, aday adına başvuru yapmaz ve işe yerleşme garantisi vermez. Kimlik numarası, parola, banka bilgisi veya başvuru belgesi göndermenizi istemeyiz. Başvuru işlemlerini yalnızca Kariyer Kapısı/e-Devlet veya ilanda belirtilen resmî kurum kanalında yapın.</p><p>Yayın yaklaşımımız hakkında ayrıntı için <a href="/ilan-dogrulama/">İlan doğrulama ve yayın ilkeleri</a>, genel sorular için <a href="/sss/">Sık sorulan sorular</a> sayfasını inceleyin.</p>"""
    make_content_page("/hakkimizda/","Hakkımızda","KamuPusula'nın amacı, bağımsız yayın ilkeleri ve kamu ilanlarını sunma yaklaşımı.","hakkimizda",about)
    verify = """<h2>Tek ilan kaynağımız</h2><p>KamuPusula'nın otomatik ilan toplama sistemi yalnızca <a href="https://kariyerkapisi.gov.tr/isealim" target="_blank" rel="noopener noreferrer">Kariyer Kapısı Kamu İşe Alım</a> platformundaki herkese açık ilanları kullanır. Üçüncü taraf ilan siteleri otomatik toplama kapsamımızda değildir.</p>
<h2>Tarama nasıl çalışır?</h2><ol><li>Önce Kariyer Kapısı'nın aktif ilan listesi alınır ve servis yanıtının beklenen biçimde olduğu kontrol edilir.</li><li>Her ilan için herkese açık ilan metni ve pozisyon/kadro ayrıntıları okunur.</li><li>Kurum, unvan, başvuru tarihleri, kontenjan, şehir ve KPSS bilgileri yalnızca kaynak metninde bulunuyorsa kaydedilir.</li><li>Resmî ilan detay bağlantısı her kaydın yanında tutulur. Kaynakta yer alan PDF bağlantısı varsa ayrıca gösterilir.</li><li>Yeni kayıtlar mükerrer kontrolünden sonra yönetici inceleme kuyruğuna eklenir. Yönetici onayı olmadan yayımlanmaz.</li></ol>
<h2>Eksik veri ve tarama hatası</h2><p>Kariyer Kapısı'na erişilemiyorsa, servis beklenmeyen yanıt döndürüyorsa veya ilan detayı okunamıyorsa bu durum tarama raporunda hata/kısmi sonuç olarak gösterilir. Doğrulanamayan boş yanıt, sıfır ilan bulundu şeklinde sunulmaz. Detay metni alınamayan ilanlarda başvuru koşulları tahmin edilmez; aday resmî sayfaya yönlendirilir.</p>
<h2>Adayların başvuru öncesi kontrolü</h2><ul><li>İlanın güncel sürümünü ve başvuru bitiş saatini Kariyer Kapısı'ndan doğrulayın.</li><li>Genel ve pozisyona özel şartların tamamını okuyun.</li><li>Diploma, bölüm, KPSS puan türü ve sınav yılı şartlarını kendi belgelerinizle karşılaştırın.</li><li>Yaş, deneyim, sertifika, ehliyet ve diğer özel koşulları kontrol edin.</li><li>Başvuruyu yalnızca Kariyer Kapısı/e-Devlet veya ilanda belirtilen resmî kurum kanalında tamamlayın.</li></ul>
<h2>Bağımsızlık ve düzeltme</h2><p>KamuPusula resmî kurum değildir ve Kariyer Kapısı tarafından işletilmez. İlanın burada listelenmesi kurumun platformumuzu onayladığı anlamına gelmez. Bilgi hatası fark ederseniz <a href="/iletisim/">iletişim sayfasından</a> ilan başlığını ve resmî kaynak bağlantısını iletin. Başvuru kararında her zaman kurumun güncel duyurusu esas alınmalıdır.</p>"""
    make_content_page("/ilan-dogrulama/","İlan doğrulama ve yayın ilkeleri","KamuPusula'daki kamu personel ilanlarını değerlendirirken izlediğimiz yaklaşım ve adaylar için kontrol listesi.","dogrulama",verify)
    terms = """<h2>1. Hizmetin niteliği</h2><p>KamuPusula, kamu personel alım duyurularını keşfetmeye yardımcı olan bağımsız bir bilgilendirme hizmetidir. İşe alım yapan kurum veya resmî başvuru mercii değildir.</p><h2>2. Bilgilerin doğruluğu</h2><p>İlan verileri kaynaklardan derlenebilir, özetlenebilir veya otomatik işlenebilir. Hata, eksiklik ve güncelleme gecikmesi yaşanabilir. Başvuru kararında kurumun resmî ilanı ve yürürlükteki mevzuat esas alınmalıdır.</p><h2>3. Başvuru ve ödeme</h2><p>KamuPusula üzerinden kamu kadrosuna başvuru yapılmaz, başvuru ücreti tahsil edilmez ve işe yerleşme garantisi verilmez. Başvuru yalnızca ilgili kurumun resmî kanalında yapılmalıdır.</p><h2>4. Üçüncü taraf bağlantılar</h2><p>Site, kamu kurumlarına ve diğer kaynaklara bağlantı verebilir. Bu sitelerin içeriği, erişilebilirliği ve gizlilik uygulamaları ilgili işletmecilerin sorumluluğundadır.</p><h2>5. Kullanım sorumluluğu</h2><p>Kullanıcı, başvuru öncesinde koşulları ve tarihleri kontrol etmekle yükümlüdür. Siteyi hukuka aykırı amaçlarla, yanıltıcı veri yaymak veya hizmeti bozmak için kullanmamalıdır.</p><h2>6. Değişiklikler</h2><p>Bu koşullar hizmetin kapsamı değiştikçe güncellenebilir. Güncel metin bu sayfada yayımlanır.</p>"""
    make_content_page("/kullanim-kosullari/","Kullanım koşulları","KamuPusula web sitesinin kullanım koşulları, bilgilendirme kapsamı ve kullanıcı sorumlulukları.","",terms)
    contact = """<h2>KamuPusula iletişim</h2>
<p>İlanlarda gördüğünüz hata, site kullanımı, gizlilik veya önerileriniz için aşağıdaki formu kullanabilirsiniz. Mesajınız yönetim panelindeki <strong>İletişim Mesajları</strong> bölümüne kaydedilir.</p>
<div class="contact-details"><p><strong>E-posta:</strong> <a href="mailto:adense43@gmail.com">adense43@gmail.com</a></p><p>Başvuru şartları ve atama işlemleri için doğrudan ilgili kamu kurumuna başvurun. KamuPusula resmî başvuru mercii değildir.</p></div>
<h2>Bize mesaj gönderin</h2>
<form id="kp-contact-form" class="contact-form" novalidate>
<label for="kp-contact-name">Adınız (isteğe bağlı)</label><input id="kp-contact-name" name="name" type="text" maxlength="120" autocomplete="name">
<label for="kp-contact-email">E-posta adresiniz <strong>(zorunlu)</strong></label><input id="kp-contact-email" name="email" type="email" maxlength="254" autocomplete="email" placeholder="ornek@mail.com" required>
<label for="kp-contact-subject">Konu</label><input id="kp-contact-subject" name="subject" type="text" maxlength="180" placeholder="Mesajınızın konusu">
<label for="kp-contact-message">Mesajınız <strong>(zorunlu)</strong></label><textarea id="kp-contact-message" name="message" rows="7" minlength="10" maxlength="10000" required placeholder="Mesajınızı en az 10 karakter olacak şekilde yazın."></textarea>
<label class="contact-consent"><input type="checkbox" name="consent" required> <span>Mesajımın yanıtlanması amacıyla verdiğim bilgilerin işlenmesini kabul ediyorum. <a href="/gizlilik/">Gizlilik politikasını</a> okudum.</span></label>
<button class="button-primary" type="submit">Mesajı gönder →</button><p id="kp-contact-status" role="status" aria-live="polite"></p>
</form>
<div class="notice">Lütfen T.C. kimlik numarası, parola, banka bilgisi, başvuru belgesi veya özel nitelikli kişisel veri göndermeyin.</div>
<script>
(function(){const form=document.getElementById('kp-contact-form');if(!form)return;const status=document.getElementById('kp-contact-status');form.addEventListener('submit',async function(e){e.preventDefault();if(!form.reportValidity())return;const button=form.querySelector('button[type="submit"]');button.disabled=true;status.textContent='Mesajınız gönderiliyor…';status.className='';const data=Object.fromEntries(new FormData(form).entries());try{const response=await fetch('https://kamupusula-api.onrender.com/contact-messages',{method:'POST',headers:{'Content-Type':'application/json','Accept':'application/json'},body:JSON.stringify(data)});const result=await response.json().catch(()=>({}));if(!response.ok)throw new Error(result.detail||'Mesaj gönderilemedi. Lütfen tekrar deneyin.');form.reset();status.textContent='Mesajınız başarıyla alındı. Teşekkür ederiz.';status.className='success';}catch(error){status.textContent=error.message;status.className='error';}finally{button.disabled=false;}});})();
</script>
<style>.contact-form{max-width:720px;padding:20px;border:1px solid var(--border,#e3e7ee);border-radius:12px;background:var(--surface,#fff)}.contact-form>label:not(.contact-consent){display:block;margin:14px 0 6px;font-weight:600}.contact-form input:not([type=checkbox]),.contact-form textarea{width:100%;padding:12px;border:1px solid var(--border,#dce2eb);border-radius:8px;font:inherit}.contact-consent{display:flex;align-items:flex-start;gap:9px;margin:16px 0}.contact-consent input{margin-top:4px}.contact-form button{margin-top:8px}.contact-details{padding:12px 16px;border-left:3px solid #0e7c74;background:var(--surface,#fff)}#kp-contact-status{min-height:22px;margin:12px 0 0}.contact-form .success{color:#188447}.contact-form .error{color:#c62828}</style>"""
    make_content_page("/iletisim/","İletişim ve geri bildirim","KamuPusula ekibine e-posta gönderin veya zorunlu e-posta alanı bulunan iletişim formunu kullanın.","",contact)
    faq_items = [
      ("KamuPusula resmî kurum mu?","Hayır. KamuPusula bağımsız bir bilgilendirme platformudur; herhangi bir kamu kurumunun resmî sitesi değildir."),
      ("KamuPusula üzerinden başvuru yapabilir miyim?","Hayır. İlanı keşfetmek için KamuPusula'yı kullanın; başvurunuzu ilanda belirtilen kurumun resmî sistemi üzerinden yapın."),
      ("İlanlar ücretsiz mi görüntülenir?","Evet. Web sitesindeki ilan arama ve keşif özellikleri ücretsizdir. KamuPusula başvuru ücreti tahsil etmez."),
      ("İlanın son başvuru tarihi kesin midir?","Platformda gösterilen tarih kaynaklardan alınan bilgidir. Kurum duyuruyu değiştirebileceği için son tarihi ve saatini resmî kaynaktan tekrar kontrol edin."),
      ("Her ilana başvurabilir miyim?","Hayır. Her ilanın öğrenim, bölüm, KPSS puan türü ve yılı, yaş, deneyim, belge ve diğer özel koşulları farklı olabilir. İlanın tamamını inceleyin."),
      ("KPSS P3, P93 ve P94 aynı mı?","Hayır. Bunlar farklı öğrenim düzeyleri için kullanılan puan türleridir. İlanda belirtilen puan türü ve sınav yılına uyulmalıdır."),
      ("İlan neden kaldırıldı?","İlanın başvuru süresi dolmuş, kurum tarafından iptal edilmiş veya güncel kaynak kontrolünde artık aktif olmadığı anlaşılmış olabilir."),
      ("KamuPusula işe yerleşme garantisi verir mi?","Hayır. Platform yalnızca duyuruları keşfetmenize yardımcı olur; atama, mülakat veya işe yerleşme garantisi vermez.")
    ]
    faq_html = '<div class="faq-list">' + "".join(f'<details class="faq-item"><summary>{esc(q)}</summary><p>{esc(a)}</p></details>' for q,a in faq_items) + '</div>'
    make_content_page("/sss/","Sık sorulan sorular","Kamu personel ilanları, KPSS şartları, başvuru tarihleri ve KamuPusula kullanımı hakkında yanıtlar.","",faq_html)
    kpss = """<h2>KPSS puan türleri neden önemlidir?</h2><p>Kamu personel alımlarında istenen KPSS puan türü, öğrenim düzeyine ve alımın niteliğine göre değişebilir. Bir ilanın puan türünü başka bir puan türüyle eşdeğer kabul etmeyin.</p><h2>P3, P93 ve P94 hakkında</h2><ul><li><b>KPSS P3:</b> Lisans düzeyindeki alımlarda sık karşılaşılan puan türüdür.</li><li><b>KPSS P93:</b> Ön lisans düzeyindeki alımlarda sık karşılaşılan puan türüdür.</li><li><b>KPSS P94:</b> Ortaöğretim düzeyindeki alımlarda sık karşılaşılan puan türüdür.</li></ul><p>Bu genel bilgilendirme, her ilanın bu puan türlerini istediği anlamına gelmez. İlanın özel koşullarında farklı puan türü, sınav yılı, taban puan veya ek şart bulunabilir.</p><h2>Başvuru öncesi hangi bilgileri karşılaştırmalısınız?</h2><ul><li>Mezuniyet düzeyiniz ve bölümünüz</li><li>İlanda belirtilen KPSS puan türü ve sınav yılı</li><li>Varsa taban puan ve puan hesaplama koşulu</li><li>Nitelik kodları, sertifika, ehliyet ve deneyim şartları</li><li>Başvuru yöntemi, gerekli belgeler ve son başvuru saati</li></ul><h2>Resmî kaynak neden esas alınmalı?</h2><p>İlanlar ve tercih kılavuzları güncellenebilir. Bu nedenle başvuruda ilgili kurumun güncel duyurusu, ÖSYM kılavuzu ve yürürlükteki mevzuat esas alınmalıdır. Bu rehber genel bilgilendirme amaçlıdır; resmî kılavuzun yerine geçmez.</p><h2>Adım adım devam edin</h2><ul><li><a href="/kpss-tercih-rehberi/">Merkezi tercih kılavuzu ve nitelik kodları rehberi</a></li><li><a href="/kamu-personel-alimi-basvuru-rehberi/">Kamu personel alımında başvuru, belge ve güvenlik rehberi</a></li><li><a href="/ilan-dogrulama/">KamuPusula ilan doğrulama ve yayın ilkeleri</a></li></ul>"""
    make_content_page("/kpss-rehberi/","KPSS P3, P93 ve P94 rehberi","Kamu personel alımlarında KPSS puan türlerini, öğrenim düzeyini ve başvuru şartlarını kontrol etme rehberi.","rehber",kpss)
    preference_guide = """<h2>Merkezi yerleştirme ile kurum ilanı arasındaki fark</h2><p>Merkezi yerleştirmede adaylar ÖSYM tarafından yayımlanan tercih kılavuzundaki kadro ve pozisyonları tercih eder. Kurumların ayrı personel alımlarında ise başvuru, değerlendirme ve belge teslim yöntemi ilgili kurumun duyurusunda açıklanır. Bu iki sürecin tarihleri ve başvuru ekranları aynı olmak zorunda değildir.</p><h2>Tercih kılavuzu nasıl okunur?</h2><ol><li>Öğrenim düzeyinizi ve mezun olduğunuz programın kılavuzda kullanılan tam adını belirleyin.</li><li>Tercih edilecek kadronun özel koşullarını ve nitelik kodlarını tek tek okuyun.</li><li>KPSS puan türü ve geçerli sınav yılı şartını kontrol edin.</li><li>Varsa cinsiyet, yaş, sertifika, sürücü belgesi, yabancı dil veya diğer özel koşulları doğrulayın.</li><li>Tercih sırasını oluşturmadan önce kadronun görev yeri, unvanı ve çalışma koşullarını inceleyin.</li></ol><h2>Nitelik kodları neden önemlidir?</h2><p>Nitelik kodları, mezuniyet alanı ve diğer özel koşulların standart biçimde tanımlanmasına yardımcı olur. Kodun yalnızca kısa açıklamasına bakmak yerine ilgili kılavuzdaki tam açıklamasını okuyun. Bir programın benzer isim taşıması, otomatik olarak denk olduğu anlamına gelmez. Tereddütte ÖSYM'nin güncel kılavuzunu ve yetkili açıklamalarını esas alın.</p><h2>Tercih öncesi kontrol listesi</h2><ul><li>Mezuniyet programı ve öğrenim düzeyi doğru mu?</li><li>KPSS puan türü ve sınav yılı uygun mu?</li><li>Özel koşulların tamamı karşılanıyor mu?</li><li>Görev yeri ve unvan tercihlerinize uygun mu?</li><li>Tercih işlemi doğru aday hesabından tamamlandı mı?</li><li>Tercih sonrasında sistemin verdiği onay/kayıt bilgisi saklandı mı?</li></ul><h2>Resmî kaynaklar</h2><p>Merkezi yerleştirme ve tercih kılavuzları için <a href="https://www.osym.gov.tr/" target="_blank" rel="noopener noreferrer">ÖSYM'nin resmî internet sitesini</a> kullanın. Kurumların kendi alımları için ilgili kurumun duyurusu ve başvuru portalı geçerlidir. Eski dönem kılavuzları güncel başvuru koşulu olarak kullanılmamalıdır.</p>"""
    make_content_page("/kpss-tercih-rehberi/","KPSS Merkezi Tercih Rehberi: Kılavuz ve Nitelik Kodları","ÖSYM merkezi yerleştirme tercih kılavuzunu okuma, nitelik kodlarını kontrol etme ve tercih öncesi aday kontrol listesi.","rehber",preference_guide)
    application_guide = """<h2>1. İlanın kaynağını doğrulayın</h2><p>İlanı yayımlayan kurumun resmî internet sitesini veya duyuruda belirtilen yetkili başvuru sistemini açın. Sosyal medya paylaşımı, arama sonucu özeti veya üçüncü taraf ilan sayfası tek başına başvuru kaynağı değildir.</p><h2>2. Uygunluk şartlarını birlikte değerlendirin</h2><p>Öğrenim düzeyi, bölüm/program, KPSS puan türü ve sınav yılı, asgari puan, yaş, deneyim, sertifika, ehliyet, ikamet ve diğer özel şartları bir bütün olarak okuyun. Bir koşulu karşılamak diğer koşulları otomatik olarak karşıladığınız anlamına gelmez.</p><h2>3. Başvuru belgelerini hazırlayın</h2><p>İlanın istediği belgeler pozisyona göre değişebilir. Diploma veya mezuniyet belgesi, KPSS sonuç bilgisi, kimlik bilgileri, fotoğraf, sertifika, sürücü belgesi ve deneyim belgesi istenebilir. Yalnızca duyuruda talep edilen belgeleri, belirtilen format ve boyutlarda hazırlayın.</p><h2>4. Başvuru kanalını ve takvimi kontrol edin</h2><p>Başvurular elektronik sistem, kurum portalı, Kariyer Kapısı, ÖSYM sistemi veya ilanda açıklanan başka bir yöntemle alınabilir. Başlangıç ve bitiş tarihinin yanında son günün saatini, belge yükleme kurallarını ve başvurunun onaylanması için gereken son adımı kontrol edin.</p><h2>5. Başvurunun tamamlandığını doğrulayın</h2><p>Formu doldurmak her zaman başvurunun tamamlandığı anlamına gelmez. Sistem başvuru numarası, onay belgesi veya başvuru durumu gösterebilir. Son ekranda tamamlandı/onaylandı bilgisini gördüğünüzden emin olun ve kişisel cihazınızda güvenli biçimde saklayın.</p><h2>Dolandırıcılık ve güvenlik uyarısı</h2><p>KamuPusula başvuru ücreti tahsil etmez, aday adına başvuru yapmaz ve işe yerleştirme garantisi vermez. Başvuru için para isteyen, kişisel şifre veya banka bilgisi talep eden üçüncü taraflara dikkat edin. Başvuru ve ödeme işlemlerini yalnızca kurumun resmî alan adındaki güvenli sistemde gerçekleştirin.</p><h2>İlgili resmî kaynaklar</h2><ul><li><a href="https://www.osym.gov.tr/" target="_blank" rel="noopener noreferrer">ÖSYM</a> – merkezi yerleştirme, sınav ve tercih kılavuzları</li><li><a href="https://kariyerkapisi.gov.tr/" target="_blank" rel="noopener noreferrer">Kariyer Kapısı</a> – kurumların kullandığı kamu işe alım ve kariyer hizmetleri</li><li><a href="https://www.turkiye.gov.tr/" target="_blank" rel="noopener noreferrer">e-Devlet Kapısı</a> – kurumların yönlendirdiği kimlik doğrulamalı kamu hizmetleri</li></ul>"""
    make_content_page("/kamu-personel-alimi-basvuru-rehberi/","Kamu Personel Alımı Başvuru Rehberi: Belgeler ve Süreç","Kamu personel alım ilanında resmî kaynak doğrulama, uygunluk kontrolü, belge hazırlığı ve başvurunun tamamlanması.","rehber",application_guide)

    # Focused, genuinely useful search landing pages. Each guide has a distinct
    # user intent, practical checklist, internal links and live matching listings.
    nonindexable_guide_paths = set()
    def publish_guide(path, title, desc, body_html, terms, search_url):
        matching = []
        for job in jobs:
            haystack = fold(" ".join(str(job.get(k) or "") for k in ("title","institution","description","recruitment_type","institution_type")))
            if any(fold(term) in haystack for term in terms):
                matching.append(job)
        cards_html = "".join(job_card(job) for job in matching[:4])
        if cards_html:
            related = '<h2>İlgili güncel ilanlar</h2><div class="job-grid" style="grid-template-columns:1fr">' + cards_html + '</div>'
        else:
            related = '<h2>Güncel ilanları takip edin</h2><p>Bu rehberin konusu için şu anda eşleşen aktif ilan bulunmuyor. Yeni duyurular yayımlandığında ilan aramasından kontrol edebilirsiniz.</p>'
        thin_overlap_paths = {"/lise-mezunu-kamu-personel-alimi/", "/onlisans-mezunu-memur-alimi/", "/lisans-mezunu-memur-alimi/"}
        guide_word_count = len(re.findall(r"\b[\wçğıöşüÇĞİÖŞÜ-]+\b", re.sub(r"<[^>]*>", " ", body_html)))
        guide_indexable = guide_word_count >= 400 and path not in thin_overlap_paths
        guide_ads_enabled = guide_indexable
        if not guide_indexable:
            nonindexable_guide_paths.add(path)
        inline_ad = ad_slot("guide-inline-"+slugify(path),"leaderboard") if guide_ads_enabled else ""
        inner = body_html + inline_ad + related + f'<p><a class="button-primary" href="{search_url}">İlgili ilanları ara →</a></p><p class="notice">Bu içerik genel bilgilendirmedir. Başvuru koşulları, puan türü ve tarihler için kurumun güncel resmî duyurusu ve ÖSYM kılavuzları esas alınmalıdır.</p>'
        make_content_page(path,title,desc,"rehber",inner,robots="index,follow" if guide_indexable else "noindex,follow",ads_enabled=guide_ads_enabled,schema={"@context":"https://schema.org","@type":"WebPage","name":title,"description":desc,"url":BASE+path,"inLanguage":"tr-TR","isPartOf":{"@type":"WebSite","name":"KamuPusula","url":BASE+"/"}})
        return path

    guides = [
      ("/kpss-p3-lisans/","KPSS P3 ile Lisans Mezunu Memur Alımı Rehberi","KPSS P3 puan türü, lisans mezunu kamu personel alımı, bölüm ve nitelik şartları için başvuru kontrol rehberi.",
       """<h2>KPSS P3 nedir ve hangi alımlarda kullanılır?</h2><p>KPSS P3, lisans düzeyindeki adayların kamu personel alımlarında karşılaşabildiği puan türlerinden biridir. Ancak her lisans kadrosu P3 puanı istemez. Kurum ilanı, merkezi yerleştirme kılavuzu ve özel alım duyurusunda belirtilen puan türü ile sınav yılı esas alınmalıdır.</p><h2>Lisans mezunu memur alımında hangi şartlara bakılır?</h2><p>Önce mezun olduğunuz lisans programının ilanda istenen bölümle aynı olup olmadığını kontrol edin. Ardından KPSS puan türü, sınav yılı, taban puan, varsa yaş şartı, yabancı dil, sertifika, deneyim ve özel koşulları birlikte değerlendirin. Benzer bölüm adları her zaman eşdeğer kabul edilmez.</p><h2>Başvuru öncesi kontrol listesi</h2><ul><li>Mezuniyet alanı ve diploma koşulu</li><li>KPSS P3 veya ilanda belirtilen diğer puan türü</li><li>KPSS sınav yılı ve varsa asgari puan</li><li>Nitelik kodları ve özel şartlar</li><li>Başvuru kanalı, belgeler ve son başvuru saati</li></ul><h2>KPSS P3 puanıyla hangi kurumlara başvurulabilir?</h2><p>Bakanlıklar, üniversiteler, belediyeler ve diğer kamu kurumları farklı unvan ve şartlarla personel alımı yapabilir. Tek bir kurum veya kadro listesi sürekli geçerli değildir; güncel ilanları ve ÖSYM tercih kılavuzlarını takip etmek gerekir.</p><h2>Yanlış başvuru riskini azaltın</h2><p>İlan başlığında lisans yazması tek başına yeterli değildir. İlanın nitelik kodları ve özel koşulları başvuru hakkını belirler. Tereddütte ilgili kurumun personel biriminden yazılı açıklama isteyin.</p>""",
       ["lisans","kpss p3","uzman","mühendis","memur"],"/ilanlar/?q=lisans"),
      ("/kpss-p93-onlisans/","KPSS P93 ile Ön Lisans Memur Alımı Rehberi","KPSS P93 puan türüyle ön lisans mezunu personel alımı, bölüm şartları ve başvuru adımları.",
       """<h2>KPSS P93 hangi adaylar için önemlidir?</h2><p>KPSS P93, ön lisans düzeyindeki adayların kamu personel alımlarında karşılaşabildiği puan türüdür. Her ön lisans ilanının P93 istediği varsayılmamalıdır; kurumun duyurusunda yazan puan türü, sınav yılı ve varsa taban puan kontrol edilmelidir.</p><h2>Ön lisans bölüm şartı nasıl okunur?</h2><p>İlanda belirli program veya program grupları istenebilir. Diploma adınızın, mezuniyet tarihinizin ve varsa YÖK program eşleştirmesinin ilandaki koşulla uyumlu olduğundan emin olun. Benzer görünen bölüm isimleri otomatik olarak denk sayılmaz.</p><h2>Başvuru kontrol listesi</h2><ul><li>Ön lisans mezuniyet programı ve mezuniyet durumu</li><li>KPSS P93 puanı, sınav yılı ve taban puan</li><li>Nitelik kodları ve özel başvuru koşulları</li><li>Vardiya, saha görevi, ehliyet veya sertifika şartları</li><li>Başvuru yöntemi ve son tarih</li></ul><h2>Ön lisans mezunları nerelerde personel alımı bulabilir?</h2><p>Kamu kurumları ve üniversiteler, ihtiyaçlarına göre büro personeli, tekniker ve farklı destek pozisyonları için alım duyurabilir. Unvan tek başına yeterli değildir; öğrenim alanı ve ilandaki özel şartlar birlikte değerlendirilmelidir.</p><h2>Merkezi yerleştirme ve kurum ilanı</h2><p>Merkezi yerleştirmelerde ÖSYM tercih kılavuzu, kurumların ayrı personel alımlarında ise ilgili kurum duyurusu belirleyicidir. Tercih ve başvuru tarihlerini farklı süreçlerle karıştırmayın.</p>""",
       ["ön lisans","onlisans","kpss p93","tekniker","büro personeli"],"/ilanlar/?q=ön lisans"),
      ("/kpss-p94-lise/","KPSS P94 ile Lise Mezunu Kamu Personel Alımı","KPSS P94 puan türü, ortaöğretim mezunu memur ve kamu personeli alımı şartları için kapsamlı rehber.",
       """<h2>KPSS P94 nedir?</h2><p>KPSS P94, ortaöğretim düzeyindeki adayların kamu personel alımlarında karşılaşabildiği puan türüdür. Lise mezunu olmak tek başına her ilana başvuru hakkı vermez. İlanda belirtilen sınav yılı, puan türü, taban puan ve diğer koşullar birlikte aranır.</p><h2>Lise mezunu kamu personeli alımlarında hangi şartlar olabilir?</h2><p>Unvana göre mezuniyet alanı, yaş, sürücü belgesi, sertifika, fiziki yeterlilik, vardiyalı çalışma veya güvenlik soruşturması gibi şartlar bulunabilir. Bu şartların tamamı her ilanda aranmaz; yalnızca ilgili duyuruda yazan koşulları esas alın.</p><h2>Başvuru öncesi kontrol listesi</h2><ul><li>Ortaöğretim mezuniyet ve alan şartı</li><li>KPSS P94 puanı, sınav yılı ve varsa taban puan</li><li>Yaş ve diğer özel şartlar</li><li>İstenen belge, sertifika ve ehliyet</li><li>Başvurunun elektronik mi şahsen mi yapılacağı</li><li>Son başvuru tarihi ve saat dilimi</li></ul><h2>Lise mezunları hangi unvanları takip edebilir?</h2><p>Kurum ihtiyacına göre destek personeli, hizmetli, güvenlik görevlisi, teknisyen ve benzeri unvanlarda duyurular çıkabilir. Unvan örnekleri başvuru garantisi değildir; ilgili pozisyonun eğitim ve özel şartları mutlaka okunmalıdır.</p><h2>KPSS P94 ile başvuru yaparken dikkat</h2><p>ÖSYM merkezi yerleştirme kılavuzundaki nitelik kodlarıyla kurumların kendi başvuru ilanları farklı süreçler içerebilir. Tercih kılavuzundaki kodu ve kurum duyurusundaki belge listesini ayrı ayrı kontrol edin.</p>""",
       ["ortaöğretim","lise","kpss p94","destek personeli","hizmetli"],"/ilanlar/?q=lise"),
      ("/lise-mezunu-kamu-personel-alimi/","Lise Mezunu Kamu Personel Alımı: Şartlar ve Başvuru Rehberi","Lise mezunu adaylar için kamu personel alımı, KPSS P94, unvanlar ve başvuru şartları.",
       """<h2>Lise mezunu adaylar kamuya nasıl başvurur?</h2><p>Lise mezunları için kamu personel alımları merkezi yerleştirme veya kurumların ayrı ilanları üzerinden yapılabilir. Başvuru yolu, puan türü ve şartlar her duyuruda değişebilir. İlk adım, ilan metninde ortaöğretim mezuniyetinin kabul edilip edilmediğini doğrulamaktır.</p><h2>KPSS P94 şartı</h2><p>Birçok ortaöğretim düzeyi alımda KPSS P94 puanı istenebilir; fakat her pozisyon için aynı puan türü veya sınav yılı geçerli değildir. İlanın puan koşulunu aynen kontrol edin.</p><h2>Hangi pozisyonlar ilan edilebilir?</h2><p>Kurumların personel ihtiyacına göre destek personeli, hizmetli, teknisyen, güvenlik görevlisi ve farklı yardımcı hizmet unvanları yayımlanabilir. Bu örnekler sürekli açık kadro listesi değildir; yalnızca gerçek ve güncel ilan bulunduğunda başvuru yapılabilir.</p><h2>Gerekli olabilecek belgeler</h2><p>Kimlik ve mezuniyet bilgileri, KPSS sonuç bilgisi, fotoğraf, sertifika, sürücü belgesi veya adli sicil belgesi istenebilir. Belge listesi kurum ve pozisyona göre değiştiğinden başvuru ekranındaki güncel talimatı izleyin.</p><h2>Başvuru güvenliği</h2><p>Başvuru ve ödeme işlemlerini yalnızca kurumun resmî sistemi üzerinden yapın. KamuPusula başvuru ücreti toplamaz ve işe yerleşme garantisi vermez.</p>""",
       ["lise","ortaöğretim","kpss p94","hizmetli","destek personeli"],"/ilanlar/?q=lise"),
      ("/onlisans-mezunu-memur-alimi/","Ön Lisans Mezunu Memur Alımı ve KPSS P93 Rehberi","Ön lisans mezunları için kamu personel ilanları, KPSS P93, bölüm ve nitelik kodu kontrolü.",
       """<h2>Ön lisans mezunları için kamu alımı</h2><p>Ön lisans mezunları, merkezi yerleştirme ve kurumların özel personel ilanlarını takip edebilir. Her kadro belirli programlardan mezuniyet veya ek koşul isteyebilir. İlan başlığından hareketle bölümünüzün uygun olduğunu varsaymayın.</p><h2>KPSS P93 ve nitelik kodları</h2><p>KPSS P93 ön lisans düzeyinde kullanılan puan türlerinden biridir. Tercih kılavuzlarında yer alan nitelik kodları, mezuniyet programı ve diğer koşulların yorumlanmasında önemlidir. Kodların güncel açıklamasını ilgili ÖSYM kılavuzundan kontrol edin.</p><h2>Başvuru için kontrol edilecekler</h2><ul><li>Mezun olunan programın tam adı</li><li>KPSS P93 puan türü ve geçerli sınav yılı</li><li>Varsa taban puan ve nitelik kodları</li><li>Ehliyet, sertifika, deneyim veya yaş şartı</li><li>Tercih/başvuru yöntemi ve son tarih</li></ul><h2>Tekniker ve büro pozisyonları</h2><p>Kurumlar ihtiyaçlarına göre tekniker, büro personeli ve destek görevlerinde ilan yayımlayabilir. Her pozisyonun mezuniyet alanı ve görev tanımı farklıdır. İlanın tam metnini okumadan başvuru kararı vermeyin.</p>""",
       ["ön lisans","önlisans","kpss p93","tekniker","büro"],"/ilanlar/?q=ön lisans"),
      ("/lisans-mezunu-memur-alimi/","Lisans Mezunu Memur Alımı ve KPSS P3 Rehberi","Lisans mezunu kamu personel alımı, KPSS P3, bölüm şartları ve kurum başvuruları.",
       """<h2>Lisans mezunları için kamu personel alım yolları</h2><p>Lisans mezunları, merkezi yerleştirme tercihlerini ve kamu kurumlarının kendi personel alım duyurularını takip edebilir. Bu iki süreçte başvuru ekranı, belge ve değerlendirme yöntemi farklı olabilir.</p><h2>KPSS P3 ve bölüm şartları</h2><p>KPSS P3 lisans düzeyinde karşılaşılan puan türlerinden biridir; ancak bazı meslek ve kurum alımlarında farklı puan türleri, alan sınavları veya ek koşullar bulunabilir. İlanın belirttiği puan türü ve sınav yılı dışına çıkmayın.</p><h2>Özel şartları birlikte okuyun</h2><p>Mezuniyet programı, yabancı dil, deneyim, mesleki belge, yaş sınırı ve nitelik kodları kadroya göre değişebilir. Bölümünüzün benzer ad taşıması tek başına yeterlilik kanıtı değildir.</p><h2>Başvuru öncesi kontrol listesi</h2><ul><li>Diplomadaki bölüm adı ve mezuniyet tarihi</li><li>KPSS puan türü, sınav yılı ve taban puan</li><li>Varsa yabancı dil ve mesleki yeterlilik şartı</li><li>Başvuru belgeleri ve resmî başvuru kanalı</li><li>Son başvuru tarihi ve saat</li></ul>""",
       ["lisans","kpss p3","mühendis","uzman","memur"],"/ilanlar/?q=lisans"),
      ("/sozlesmeli-personel-alimi/","Sözleşmeli Personel Alımı: Başvuru ve Şartlar Rehberi","Kamu kurumlarında sözleşmeli personel alımı, 4/B ilanları, başvuru şartları ve değerlendirme süreci.",
       """<h2>Sözleşmeli personel alımı nedir?</h2><p>Kamu kurumları, mevzuatta tanımlanan usul ve pozisyonlar kapsamında sözleşmeli personel alımı yapabilir. İlanın dayanağı, çalışma statüsü, sözleşme süresi ve ücret bilgisi duyuruda açıklanmalıdır. Her sözleşmeli pozisyon aynı şartlara tabi değildir.</p><h2>4/B ilanlarında nelere bakılır?</h2><p>İlanlarda öğrenim düzeyi, KPSS puan türü ve yılı, taban puan, bölüm, deneyim, sertifika ve özel şartlar bulunabilir. Bazı alımlarda sözlü veya uygulamalı değerlendirme yapılabilir; yöntemi ilan metninden doğrulayın.</p><h2>Başvuru belgeleri ve takvim</h2><p>Başvuru formu, diploma, KPSS sonuç belgesi, özgeçmiş veya mesleki belgeler istenebilir. Başvurunun Kariyer Kapısı, kurumun kendi sistemi veya başka bir resmî kanal üzerinden yapılacağı ilanda belirtilir.</p><h2>Atama ve sözleşme öncesi</h2><p>Çalışma yeri, ücret, görev tanımı, sözleşme hükümleri ve göreve başlama belgelerini kurumun resmî açıklamalarından inceleyin. Genel internet yazıları, ilan veya mevzuatın yerine geçmez.</p>""",
       ["sözleşmeli","sozlesmeli","4/b","personel"],"/ilanlar/?q=sözleşmeli"),
      ("/belediye-personel-alimi/","Belediye Personel Alımı: Memur, İşçi ve Sözleşmeli Kadrolar","Belediye personel alımı, zabıta, itfaiye, memur ve işçi ilanları için başvuru rehberi.",
       """<h2>Belediyeler hangi personel alımlarını duyurabilir?</h2><p>Belediyeler ve bağlı kuruluşlar, ihtiyaç ve mevzuata göre memur, sözleşmeli personel, işçi, zabıta memuru, itfaiye eri ve farklı unvanlarda alım ilanları yayımlayabilir. Her unvanın başvuru ve değerlendirme şartları farklıdır.</p><h2>Zabıta ve itfaiye alımlarında ek şartlar</h2><p>İlanın niteliğine göre yaş, boy-kilo, sürücü belgesi, fiziki yeterlilik, uygulamalı sınav veya sözlü sınav koşulları bulunabilir. Bu şartları tüm belediye alımlarına genellemeyin; ilgili belediyenin ilan metnini esas alın.</p><h2>Belediye memur alımında KPSS</h2><p>KPSS puan türü ve taban puan, öğrenim düzeyi ve unvana göre değişebilir. Başvuru takvimi, gerekli belgeler ve sınav aşamaları belediyenin resmî duyurusunda yer alır.</p><h2>Başvuruyu nereden yapmalısınız?</h2><p>İlan, belediyenin resmî internet sitesinde veya yetkili başvuru kanalında yayımlanır. Başvuru formunu, şahsen teslim koşulunu, posta kabul edilip edilmediğini ve evrak teslim saatlerini dikkatle okuyun.</p>""",
       ["belediye","zabıta","zabita","itfaiye","işçi","memur"],"/ilanlar/?q=belediye")
    ]

    # Original editorial knowledge base: practical decision guides written for
    # candidates, not thin keyword landing pages. Each page includes a distinct
    # workflow, examples, checklists, caveats and links to primary sources.
    guide_paths = []
    original_guides = [
      ("/ilan-okuma-ve-uygunluk-kontrolu/","Kamu Personel İlanı Nasıl Okunur? Adaylar İçin Uygunluk Kontrol Rehberi","Bir kamu personel alım ilanını baştan sona inceleme; kadro, öğrenim, bölüm, KPSS, yaş, belge, takvim ve başvuru yöntemini tek tek doğrulama rehberi.",
       """<p>Bir personel alım ilanını değerlendirirken yalnızca unvanı veya başlıktaki “memur alımı” ifadesini okumak yeterli değildir. Başvuru hakkını çoğu zaman ilan metninin farklı bölümlerine dağılmış koşullar birlikte belirler. Bu rehber, ilanı sistemli biçimde incelemek ve başvuru öncesinde kendi kontrol kaydınızı oluşturmak için hazırlanmıştır.</p>
<h2>1. Önce duyurunun kim tarafından yayımlandığını bulun</h2><p>İlanın yayımlayan kurumunu, duyuru tarihini, varsa ilan/başvuru numarasını ve resmî kaynak adresini not edin. Üçüncü taraf bir sitede gördüğünüz ilanı, kurumun kendi duyurusuyla karşılaştırın. Kurumun duyurusunda değişiklik, düzeltme veya iptal metni bulunup bulunmadığını da kontrol edin. Bir arama motoru özeti veya sosyal medya görseli, resmî duyurunun yerine geçmez.</p>
<h2>2. Kadro ve pozisyon bilgisini birbirinden ayırın</h2><p>Unvan, istihdam şekli, birim, görev yeri ve kontenjanı ayrı ayrı okuyun. Aynı kurumun farklı şehirlerde veya farklı birimlerde açtığı pozisyonların şartları birbirinden farklı olabilir. “Büro personeli” gibi aynı unvanın altında farklı öğrenim alanları, görev tanımları veya özel koşullar bulunabilir. Kontenjanın genel toplam mı yoksa her birim için ayrı mı verildiğini kontrol edin.</p>
<h2>3. Öğrenim ve bölüm şartını diploma bilginizle karşılaştırın</h2><p>İlanda yalnızca “lisans mezunu” yazıyorsa bile devamındaki bölüm listesi veya nitelik kodları belirleyici olabilir. Mezun olduğunuz programın tam adını, öğrenim düzeyini ve mezuniyet durumunuzu karşılaştırın. “İlgili alan”, “eşdeğer program” veya belirli program adları gibi ifadeleri kendi yorumunuzla genişletmeyin. Tereddütte kurumdan yazılı açıklama isteyin; benzer isimli bölümlerin otomatik olarak denk olduğunu varsaymayın.</p>
<h2>4. KPSS koşulunu dört ayrı başlıkta kontrol edin</h2><ul><li><b>Puan türü:</b> İlanda P3, P93, P94 veya başka bir puan türü mü isteniyor?</li><li><b>Sınav yılı:</b> Hangi KPSS sınav sonucunun kabul edildiği açıkça belirtilmiş mi?</li><li><b>Asgari puan:</b> Bir taban puan var mı; varsa puanın hangi tür ve yıla ait olduğu yazıyor mu?</li><li><b>Değerlendirme yöntemi:</b> Puan sıralaması, yazılı/sözlü sınav veya başka bir değerlendirme aşaması var mı?</li></ul><p>Bir ilanda “KPSS puanı” denmesi, tüm puan türlerinin kabul edildiği anlamına gelmez. Metindeki ifade ile başvuru ekranındaki seçeneklerin aynı olduğundan emin olun.</p>
<h2>5. Özel koşulları ayrı bir listeye çıkarın</h2><p>Yaş sınırı, deneyim, sertifika, yabancı dil, sürücü belgesi, ikamet, vardiya, fiziki yeterlilik veya güvenlik şartı bulunabilir. Her koşul için “isteniyor / istenmiyor / açıklama gerekli” şeklinde not tutun. “Gerektiğinde belge sunulur” gibi ifadelerin hangi aşamada belge isteneceğini açıklayıp açıklamadığını kontrol edin.</p>
<h2>6. Takvim ve başvuru yöntemini doğrulayın</h2><p>Başlangıç ve bitiş tarihini, son günün saatini, saat dilimini ve başvurunun hangi sistemden yapılacağını not edin. Elektronik başvuruda taslak kaydetmek, formu göndermekle aynı şey değildir. Başvuru tamamlandığında sistemin verdiği onay veya başvuru numarasını saklayın. Şahsen veya posta yoluyla başvuru isteniyorsa teslim adresi, kabul edilen tarih ve evrakın ulaşma şartı ilan metninden doğrulanmalıdır.</p>
<h2>Örnek inceleme: varsayımsal bir ilan</h2><p>Aşağıdaki örnek gerçek bir kurum ilanı değildir; kontrol yöntemini göstermek için oluşturulmuş varsayımsal bir senaryodur. Bir kurumun “büro personeli” unvanıyla lisans mezunu, belirli bir bölümden mezun, KPSS P3 puanı en az 70 olan ve son başvuru günü saat 17.00'ye kadar çevrim içi başvuru isteyen bir duyuru yayımladığını düşünün. Adayın yalnızca P3 puanının 72 olması yeterli değildir. Bölümünün istenen programla eşleşmesi, kabul edilen KPSS sınav yılına sahip olması, varsa diğer özel koşulları karşılaması ve formu son saatten önce onaylaması gerekir. Bu halkalardan biri eksikse başvuru uygunluğu kesinleşmiş sayılmaz.</p>
<h2>Kişisel kontrol tablonuz</h2><table><thead><tr><th>Kontrol</th><th>Benim durumum</th><th>Doğrulama kaynağı</th></tr></thead><tbody><tr><td>Öğrenim ve bölüm</td><td>Uygun / değil / belirsiz</td><td>Diploma ve ilan metni</td></tr><tr><td>KPSS türü ve yılı</td><td>Uygun / değil / belirsiz</td><td>ÖSYM sonuç belgesi ve ilan</td></tr><tr><td>Asgari puan</td><td>Karşılıyor / karşılamıyor</td><td>İlanın özel şartı</td></tr><tr><td>Yaş ve diğer özel koşullar</td><td>Uygun / değil / belirsiz</td><td>İlanın tam metni</td></tr><tr><td>Belgeler ve başvuru takvimi</td><td>Hazır / eksik</td><td>Resmî başvuru kılavuzu</td></tr></tbody></table>
<h2>Başvurudan önce son beş dakika</h2><ol><li>İlanın en son yayımlanan sürümünü açın.</li><li>Düzeltme, ek duyuru veya iptal olup olmadığını kontrol edin.</li><li>Başvuru ekranındaki unvan ve tercih/pozisyon bilgisini tekrar okuyun.</li><li>Gönderimden sonra başvuru durumunun tamamlandığını doğrulayın.</li><li>Başvuru onayını ve resmî duyurunun bağlantısını saklayın.</li></ol>
<h2>Resmî kaynaklar</h2><p>Merkezi sınav ve tercih bilgileri için <a href="https://www.osym.gov.tr/" target="_blank" rel="noopener noreferrer">ÖSYM</a>; kurumların kendi alımları için ilgili kurumun resmî duyuru ve başvuru sayfası esas alınmalıdır. KamuPusula'daki <a href="/ilan-dogrulama/">ilan doğrulama ilkeleri</a> ve <a href="/kamu-personel-alimi-basvuru-rehberi/">başvuru rehberi</a> de bu kontrolün tamamlayıcı kaynaklarıdır.</p>""",["kamu personel","memur alımı","başvuru şartı"],"/ilanlar/"),
      ("/kpss-merkezi-tercih-adimlari/","KPSS Merkezi Tercih İşlemi: Tercih Öncesi ve Sonrası Kontrol Listesi","ÖSYM merkezi yerleştirme tercih sürecini planlama, kılavuz ve nitelik kodu kontrolü, tercih onayı ve sonuç sonrası yapılacaklar.",
       """<p>Merkezi yerleştirme, kurumların ayrı personel alım ilanlarıyla aynı başvuru yöntemi değildir. Bu sayfa, merkezi yerleştirme kılavuzuyla tercih yapacak adayların süreci daha kontrollü yürütmesi için hazırlanmış bir çalışma rehberidir. Döneme ait tarih, kadro, nitelik kodu ve işlem kuralları yalnızca ilgili ÖSYM kılavuzundan doğrulanmalıdır.</p>
<h2>Merkezi yerleştirme ile kurum ilanını ayırt edin</h2><p>Merkezi yerleştirmede tercih edilecek kadrolar, kontenjanlar ve koşullar ÖSYM'nin ilgili dönem kılavuzunda yayımlanır. Kurumların kendi ilanlarında ise başvuru formu, değerlendirme ve sınav süreci kurumun duyurusuna göre yürür. Bir kurum ilanındaki başvuru tarihini merkezi tercih takvimi gibi kullanmayın; iki sürecin ekranları ve son onay adımları farklı olabilir.</p>
<h2>Tercih kılavuzunu doğru sürümden açın</h2><p>ÖSYM'nin resmî sitesinde ilgili yerleştirme döneminin kılavuzunu ve varsa güncelleme duyurularını bulun. Kılavuzun yayın tarihi, tercih başlangıç/bitiş zamanı, tercih sayısı sınırı ve özel açıklamalarını not edin. Önceki yılın kılavuzu yalnızca kavramları anlamaya yardımcı olabilir; güncel kadro ve şartları belirlemez.</p>
<h2>Nitelik kodu nasıl incelenir?</h2><p>Kadro satırında yer alan her kodun kılavuzdaki tam açıklamasını bulun. Kodlar mezuniyet programı, sertifika, ehliyet, yabancı dil veya başka özel şartları tanımlayabilir. Sadece kod numarasını başka bir sitede aratıp kısa bir özete güvenmeyin; aynı kılavuzun açıklamalar bölümünü okuyun. Birden fazla kod varsa hepsinin birlikte karşılanması gerekebilir.</p>
<h2>Tercih listesi oluşturmadan önce</h2><ol><li>Öğrenim düzeyinizi doğru tercih grubuyla eşleştirin.</li><li>Mezuniyet programınızın kılavuzda kabul edilen adla uyuştuğunu doğrulayın.</li><li>İstenen KPSS puan türü ve sınav yılına sahip olduğunuzu kontrol edin.</li><li>Her kadronun özel nitelik kodlarını tek tek okuyun.</li><li>Görev yeri, unvan, çalışma koşulları ve varsa özel hizmet şartlarını değerlendirin.</li><li>Tercih sıralamasını yalnızca gerçekçi biçimde kabul edebileceğiniz kadrolara göre oluşturun.</li></ol>
<h2>Tercih sırası konusunda sık yapılan hata</h2><p>Tercih sırası, adayın gerçekten istediği ve koşullarını karşıladığı kadroları ifade etmelidir. Bir kadronun yalnızca şehir veya kurum adı cazip geldiği için listeye eklenmesi doğru bir yöntem değildir. Önce koşulları karşılamadığınız kadroları eleyin; kalan seçenekleri kendi önceliklerinize göre sıralayın. Yerleştirme sisteminin çalışma biçimi ve tercih sonuçlarının değerlendirilmesi için ilgili dönemin kılavuzundaki açıklamaları esas alın.</p>
<h2>Tercih işlemini sonlandırma</h2><p>Tercihleri sisteme girmek, işlemin tamamlandığını tek başına kanıtlamayabilir. Kılavuzda belirtilen kaydetme, onaylama veya sonlandırma adımını uygulayın. Ekranda tercihlerin alındığını gösteren onay bilgisini kontrol edin. Son gün yoğunluğunu dikkate alarak işlemi son saate bırakmayın; sistemin duyurduğu teknik kesinti ve bakım bildirimlerini takip edin.</p>
<h2>Sonuç açıklandığında ne yapılır?</h2><p>Sonuçları yalnızca ÖSYM'nin resmî sonuç açıklama kanalı üzerinden kontrol edin. Yerleşen adaylar için kurumun istediği belge teslimi, göreve başlama ve diğer işlemler ayrıca duyurulabilir. Yerleşemeyen adaylar, sonraki dönemler için puan geçerliliği ve yeni kılavuz şartlarını yeniden incelemelidir. Eski tercih listesini yeni döneme otomatik olarak kopyalamayın.</p>
<h2>Tercih dosyanızı saklayın</h2><p>İlgili kılavuzun PDF dosyasını, tercih onayını ve sonuç belgesini kişisel cihazınızda güvenli biçimde saklayın. Bu belgeleri herkese açık bağlantılarda veya sosyal medya paylaşımlarında kimlik bilgileri görünür şekilde paylaşmayın.</p>
<p><b>Birincil kaynak:</b> <a href="https://www.osym.gov.tr/" target="_blank" rel="noopener noreferrer">ÖSYM resmî internet sitesi</a>. Bu rehber genel kullanım içindir; herhangi bir yerleştirme döneminin güncel kılavuzunun yerine geçmez.</p>""",["merkezi tercih","öSYM","tercih kılavuzu"],"/ilanlar/"),
      ("/kamu-ilanlarinda-belge-hazirligi/","Kamu Personel Alımında Belge Hazırlığı: Dosya, Beyan ve Güvenlik Rehberi","Kamu personel başvurularında belge listesini çıkarma, dosyaları hazırlama, bilgileri doğrulama ve kişisel verileri koruma rehberi.",
       """<p>Başvuru döneminde en sık yaşanan sorunlardan biri, adayın şartları karşılamasına rağmen istenen belgeyi yanlış formatta yüklemesi veya son tarihe kadar tamamlayamamasıdır. Her kurumun belge listesi farklıdır. Bu nedenle aşağıdaki rehber, her ilana uyarlanabilecek bir hazırlık yöntemi sunar; kesin belge listesi değildir.</p>
<h2>Önce ilandaki belge listesini çıkarın</h2><p>Duyuruda açıkça istenen belgeleri tek bir kontrol listesine yazın. Diploma/mezuniyet bilgisi, KPSS sonuç bilgisi, kimlik veya fotoğraf, sertifika, sürücü belgesi, deneyim belgesi ve diğer ekler yalnızca ilan talep ediyorsa hazırlanmalıdır. “Gerekirse istenir” ifadesi ile başvuru sırasında zorunlu yükleme alanını birbirinden ayırın.</p>
<h2>Belgenin güncelliğini ve okunabilirliğini kontrol edin</h2><p>Belge üzerindeki ad, soyad ve diğer bilgilerin başvuru hesabıyla tutarlı olduğundan emin olun. PDF veya görsel dosyaların tamamının göründüğünü, sayfaların ters dönmediğini ve yazıların okunabildiğini kontrol edin. Kurum dosya boyutu, uzantı veya sayfa sınırı belirtiyorsa bu sınırlara uyun. Dosyayı yeniden adlandırmak içeriğini değiştirmez; ancak anlaşılır dosya adları hazırlık sırasında karışıklığı azaltabilir.</p>
<h2>Bilgilerinizi başvuru formuyla karşılaştırın</h2><ul><li>Mezuniyet programı ve mezuniyet tarihi, resmî kayıtla tutarlı mı?</li><li>KPSS puan türü ve sınav yılı doğru seçilmiş mi?</li><li>İstenen sertifika veya deneyim belgesinin kapsamı ilan şartını karşılıyor mu?</li><li>İkamet veya görev yeri şartı varsa hangi tarih itibarıyla arandığı açıklanmış mı?</li><li>Formdaki beyanların her biri belgeyle desteklenebiliyor mu?</li></ul>
<h2>Belge yükleme ile başvuruyu onaylama farklı işlemler olabilir</h2><p>Dosyaları sisteme yükledikten sonra ön izleme veya kaydetme adımını kontrol edin. Bazı sistemlerde son bir “başvuruyu tamamla/onayla” işlemi bulunabilir. Başvurunun tamamlandığına ilişkin durum mesajı veya başvuru numarası oluşmadan işlemi bitmiş kabul etmeyin. Sonradan düzenleme imkânı olup olmadığı da ilgili duyurudan kontrol edilmelidir.</p>
<h2>Kişisel veri güvenliği</h2><p>Kimlik, diploma ve sonuç belgeleri kişisel bilgi içerir. Bu dosyaları yalnızca ilanda belirtilen resmî başvuru sistemine yükleyin. Sosyal medya mesajları, kişisel e-posta adresleri veya kaynağı belirsiz dosya yükleme bağlantılarına göndermeyin. KamuPusula, adaylardan kimlik belgesi, şifre veya başvuru dosyası talep etmez. Bir başvuru yardım hizmeti olduğunu iddia ederek şifre isteyen kişilere bilgi vermeyin.</p>
<h2>Başvuru klasörü oluşturma yöntemi</h2><p>Bilgisayarınızda veya güvenli kişisel depolama alanınızda yalnızca kendi erişiminize açık bir klasör oluşturun. İlgili ilan PDF'sini, hazırladığınız belgelerin son sürümlerini ve başvuru onayını ayrı alt klasörlerde tutun. Eski başvurulardan kalan dosyaları yeni ilana doğrudan kopyalamayın; her belgenin yeni duyurudaki şartla uyumunu yeniden kontrol edin.</p>
<h2>Son kontrol</h2><ol><li>İlanın son sürümünü ve ek duyurularını açın.</li><li>İstenen belgelerin tamamını tek tek işaretleyin.</li><li>Dosyaların okunabilirliğini ve doğru formatta olduğunu kontrol edin.</li><li>Başvuru formundaki beyanlarla belgeleri karşılaştırın.</li><li>Başvuruyu sonlandırın ve onay bilgisini saklayın.</li></ol>
<p>Belge talebinin anlamı açık değilse kurumun personel biriminden resmî açıklama alın. Bu sayfa genel hazırlık desteğidir; her ilanın özel belge listesinin yerine geçmez. <a href="/kamu-personel-alimi-basvuru-rehberi/">Başvuru süreci rehberini</a> ve <a href="/ilan-okuma-ve-uygunluk-kontrolu/">ilan uygunluk kontrolünü</a> de inceleyebilirsiniz.</p>""",["başvuru belgesi","evrak","belge hazırlığı"],"/ilanlar/"),
      ("/kamu-ilan-duyurusu-degisiklik-takibi/","Kamu Personel İlanında Düzeltme, Erteleme ve İptal Nasıl Takip Edilir?","Kamu personel alım duyurularında tarih değişikliği, ek açıklama, başvuru uzatma ve iptal bildirimlerini takip etme rehberi.",
       """<p>Bir personel alım duyurusu yayımlandıktan sonra başvuru tarihi, kontenjan, belge şartı veya başvuru yöntemi hakkında ek açıklama gelebilir. İlk gördüğünüz ilan metni her zaman son sürüm olmayabilir. Başvurunuzu tamamlamadan ve son güne kadar, duyurunun güncel durumunu kontrol etmek önemlidir.</p>
<h2>İlk duyuru ile ek duyuruyu ayırt edin</h2><p>Kurumlar değişiklikleri aynı sayfada güncelleyebilir veya ayrı bir “duyuru”, “düzeltme”, “ek ilan”, “erteleme” ya da “iptal” metni yayımlayabilir. İlk duyurunun tarihini ve bağlantısını not edin; kurumun personel alımı sayfasında aynı unvan veya ilan numarasıyla yeni bir açıklama olup olmadığını arayın.</p>
<h2>Hangi bilgiler değişmiş olabilir?</h2><ul><li>Başvuru başlangıç veya bitiş tarihi ve son saat</li><li>Kontenjan, pozisyon veya görev yeri</li><li>Öğrenim programı, KPSS puan türü veya özel koşullar</li><li>İstenen belgeler ve dosya yükleme yöntemi</li><li>Sınav, mülakat veya sonuç açıklama takvimi</li><li>Başvurunun tamamen iptal edilmesi veya yeniden açılması</li></ul><p>Bir değişiklik duyurusu yalnızca belirli bir koşulu etkileyebilir. Değişen maddeyi okuyup diğer hükümleri de ilk ilanla birlikte değerlendirin.</p>
<h2>Başvuru süresi uzatıldıysa</h2><p>Yeni bitiş tarihini yalnızca resmî ek duyurudan alın. Başvuru sisteminin yeni tarihe göre açık olduğunu kontrol edin; eski bir haber veya üçüncü taraf sayfasındaki tarih bilgisini esas almayın. Daha önce başvuru yaptıysanız yeniden başvuru, belge güncelleme veya ek işlem gerekip gerekmediği konusunda kurumun açıklamasını okuyun.</p>
<h2>İlan iptal edildiyse</h2><p>İptal duyurusunun hangi ilanı ve hangi pozisyonları kapsadığını doğrulayın. Başvurusu alınmış adayların durumuna, varsa ücret iadesine veya yeni takvime ilişkin açıklama kurum tarafından yapılmalıdır. KamuPusula bu tür işlemleri aday adına yürütemez ve kurum kararını değiştiremez.</p>
<h2>Basit bir değişiklik takip kaydı tutun</h2><table><thead><tr><th>Kontrol alanı</th><th>Kaydedilecek bilgi</th></tr></thead><tbody><tr><td>İlan numarası / unvan</td><td>Aynı ilanı doğru eşleştirmek için</td></tr><tr><td>İlk yayın tarihi</td><td>İlk duyurunun tarihini belirlemek için</td></tr><tr><td>Son kontrol tarihi</td><td>En son ne zaman resmî sayfaya bakıldığını bilmek için</td></tr><tr><td>Değişiklik türü</td><td>Tarih, koşul, kontenjan, sınav veya iptal</td></tr><tr><td>Resmî bağlantı</td><td>Değişikliğin yayımlandığı kurum sayfası</td></tr></tbody></table>
<h2>KamuPusula'daki tarih bilgisi nasıl kullanılmalı?</h2><p>Platformda gösterilen tarih ve açıklamalar, erişilebilen kaynak kaydına dayanır. Kurum daha sonra duyuru yayımlarsa en güncel bilgi resmî kurum sayfasındadır. Bu nedenle başvuru yapmadan önce bağlantıyı tekrar açın. Tarih çelişkisi görürseniz kurumu esas alın ve <a href="/iletisim/">KamuPusula'ya hata bildirimi</a> gönderebilirsiniz.</p>
<h2>Güvenilir kontrol kaynakları</h2><p>Merkezi yerleştirme ve sınav duyuruları için <a href="https://www.osym.gov.tr/" target="_blank" rel="noopener noreferrer">ÖSYM</a>; kurumların kendi alımları için ilgili kurumun resmî internet sitesi ve başvuru portalı kullanılmalıdır. Sosyal medya veya üçüncü taraf haberleri değişikliği fark etmek için yardımcı olabilir ancak son doğrulama kaynağı değildir.</p>""",["ilan değişikliği","başvuru tarihi","personel alımı"],"/ilanlar/"),
      ("/kamupusula-yayin-ve-dogrulama-ilkeleri/","KamuPusula Yayın ve İlan Doğrulama İlkeleri","KamuPusula'nın ilanları nasıl bulduğunu, kaynakları nasıl sınıflandırdığını, düzeltme taleplerini ve editoryal sınırlarını açıklayan şeffaflık sayfası.",
       """<p>Bu sayfa KamuPusula'nın yayın yaklaşımını, ilan kayıtlarının sınırlarını ve ziyaretçilerin bilgiyi nasıl doğrulaması gerektiğini açıklar. KamuPusula bağımsız bir bilgilendirme platformudur; kamu kurumu, resmî işe alım portalı veya aday adına işlem yapan bir kuruluş değildir.</p>
<h2>İçerik türleri</h2><p>Sitede üç temel içerik türü bulunur. <b>İlan kayıtları</b>, kamu kurumlarının veya ilgili işverenlerin yayımladığı duyuruları keşfetmeye yardımcı olur. <b>Rehber içerikleri</b>, KPSS puan türleri, başvuru adımları, belge hazırlığı ve ilan okuma gibi tekrar eden aday sorularını açıklamak için editoryal olarak hazırlanır. <b>Haber ve bilgilendirme içerikleri</b> ise kamu personel gündemindeki gelişmeleri özetler. Bu içerik türleri birbirinin yerine geçmez; bir rehber, resmî ilan veya mevzuat metni değildir.</p>
<h2>Kaynak doğrulama yaklaşımı</h2><ol><li>İlanın yayımlandığı kurum veya işveren bilgisi belirlenir.</li><li>Kaynak bağlantısının erişilebilirliği ve sayfanın ilanla ilişkisi kontrol edilir.</li><li>Başvuru tarihi, unvan, öğrenim şartı ve başvuru yöntemi gibi alanlar kaynakta görülebildiği ölçüde kayda alınır.</li><li>Kaynakta doğrulanamayan alanlar kesin bilgi gibi sunulmamalı; “belirtilmemiş” veya “kontrol gerekli” olarak değerlendirilmelidir.</li><li>Başvuru öncesinde ziyaretçi, kurumun en güncel duyurusunu yeniden kontrol etmelidir.</li></ol>
<h2>Otomatik veri toplama ne anlama gelir?</h2><p>Otomatik sistemler sayfa ve duyurulardan aday ilan kayıtları oluşturabilir. Otomatik çıkarım; eksik, hatalı veya güncelliğini yitirmiş alanlar üretebilir. Bu nedenle otomatik kayıtta görünen her bilgi resmî kurum tarafından KamuPusula'ya onaylanmış sayılmaz. Platformun kaydı ile kurumun duyurusu çelişirse kurumun güncel duyurusu geçerlidir.</p>
<h2>Özgün rehber içeriklerinin amacı</h2><p>Rehber sayfaları, başka sitelerdeki ilan metinlerini yeniden yayımlamak için değil, adayların kendi kararlarını verebilmesine yardımcı olacak açıklama, kontrol listesi ve örnekler sunmak için hazırlanır. Örnek senaryolar gerçek bir kurum ilanı değilse bu durum açıkça belirtilir. Mevzuata, kılavuza veya kurumsal uygulamaya bağlı bilgilerde birincil kaynağa bağlantı verilir; tarih ve koşullar değişebileceği için okuyucu güncel resmî metni kontrol etmeye yönlendirilir.</p>
<h2>Düzeltme ve geri bildirim</h2><p>Bir ilan kaydında yanlış tarih, eksik bağlantı veya hatalı açıklama fark ederseniz <a href="/iletisim/">iletişim formundan</a> ilgili sayfanın bağlantısını ve düzeltme gerekçesini iletebilirsiniz. İnceleme için gerekli olmayan kimlik numarası, parola veya özel belge göndermeyin. Geri bildirim alınması, değişikliğin otomatik olarak kabul edildiği anlamına gelmez; kayıt kaynakla karşılaştırılarak değerlendirilir.</p>
<h2>Reklam ve editoryal bağımsızlık</h2><p>Reklam alanları, editoryal içeriğin bir parçası değildir. Reklam gösterimi, bir kurumun veya işverenin KamuPusula tarafından önerildiği ya da onaylandığı anlamına gelmez. Kullanıcılar reklamı, sayfa içeriğinden ayrı değerlendirmelidir.</p>
<h2>Okuyucunun sorumluluğu</h2><p>Başvuru kararı vermeden önce kurumun güncel duyurusunu, başvuru ekranındaki koşulları ve varsa mevzuat/kılavuz hükümlerini inceleyin. KamuPusula işe yerleşme, mülakata çağrılma veya atama garantisi vermez. Başvuru işlemi ve belgelerin teslimi ilgili kurumun yetkisindedir.</p>
<h2>İlgili sayfalar</h2><ul><li><a href="/ilan-dogrulama/">İlan doğrulama rehberi</a></li><li><a href="/ilan-okuma-ve-uygunluk-kontrolu/">İlanı okuma ve uygunluk kontrolü</a></li><li><a href="/kamu-personel-alimi-basvuru-rehberi/">Başvuru ve belge rehberi</a></li><li><a href="/iletisim/">Düzeltme ve geri bildirim formu</a></li></ul>""",["KamuPusula","ilan doğrulama"],"/ilan-dogrulama/"),
      ("/kariyer-kapisi-basvuru-rehberi/","Kariyer Kapısı Üzerinden Kamu İşe Alım Başvurusu: Aday Rehberi","Kariyer Kapısı ilanlarını bulma, başvuru şartlarını inceleme, e-Devlet ile başvuruya geçme ve başvurunun tamamlandığını kontrol etme adımları.",
       """<p>Kariyer Kapısı, kamu kurumlarının personel alım duyurularını adaylarla buluşturan dijital platformlardan biridir. Platformda bir ilanı görmek, o ilana otomatik olarak başvuru yapıldığı anlamına gelmez. Her duyurunun başvuru yöntemi, tarihleri, istenen belgeleri ve değerlendirme aşamaları kendi açıklamasına göre değişebilir. Bu rehber, ilanı bulduktan başvurunun durumunu kontrol etmeye kadar izleyebileceğiniz güvenli bir çalışma sırası sunar.</p>
<h2>1. İlanı doğru platformda bulun</h2><p>İlan aramasına <a href="https://kariyerkapisi.gov.tr/isealim" target="_blank" rel="noopener noreferrer">Kariyer Kapısı Kamu İşe Alım sayfasından</a> başlayın. Kurum veya unvan filtresi kullanırken yalnızca başlığa göre karar vermeyin. Aynı kurumun farklı pozisyonları, şehirleri veya öğrenim düzeyleri için ayrı koşulları olabilir. İlanın kurum/birim adını, pozisyon unvanını, ilan numarasını gösteriyorsa bu numarayı ve başvuru bitiş tarihini not edin.</p>
<h2>2. İlanın bütün şartlarını okuyun</h2><p>İlan detayında genel şartları ve pozisyona özel koşulları ayrı ayrı inceleyin. Öğrenim düzeyi, mezun olunan program, KPSS puan türü ve sınav yılı, asgari puan, yaş sınırı, deneyim, sertifika, yabancı dil ve görev yeri gibi koşulları tek bir kontrol listesinde toplayın. Bir koşulun ilanın özet kartında görünmemesi, ayrıntı metninde bulunmadığı anlamına gelmez. Ekli kılavuz veya PDF varsa onu da açın.</p><h3>Özet kart ile tam duyuru arasındaki fark</h3><p>Arama sonuçları ve kısa ilan kartları keşif içindir. Başvuru kararını yalnızca özet karta bakarak vermeyin. Özellikle bölüm eşdeğerliği, nitelik kodu, belge biçimi, başvuru yöntemi ve son günün saati gibi ayrıntıları tam duyurudan doğrulayın.</p>
<h2>3. Kendi belgelerinizle karşılaştırın</h2><p>Diploma veya mezuniyet belgesindeki program adını ilandaki ifadeyle karşılaştırın. KPSS sonuç belgenizdeki puan türü ve sınav yılının ilanda istenenle aynı olduğundan emin olun. Yaş, deneyim veya sertifika şartı varsa hangi tarih itibarıyla değerlendirildiğini duyurudan kontrol edin. Şartın nasıl yorumlanacağı açık değilse tahmin yürütmek yerine kurumun personel birimine yazılı soru yöneltin.</p>
<table><thead><tr><th>Kontrol alanı</th><th>Bakılacak belge veya bilgi</th><th>Sonuç</th></tr></thead><tbody><tr><td>Öğrenim ve bölüm</td><td>Diploma / mezuniyet kaydı</td><td>Uygun / değil / sorulmalı</td></tr><tr><td>KPSS</td><td>Puan türü, sınav yılı ve puan</td><td>Uygun / değil / yok</td></tr><tr><td>Özel koşullar</td><td>Yaş, deneyim, sertifika ve diğer belgeler</td><td>Karşılandı / eksik</td></tr><tr><td>Takvim</td><td>Başlangıç, bitiş ve varsa saat</td><td>Takvime eklendi</td></tr></tbody></table>
<h2>4. Başvuru ekranına güvenli şekilde geçin</h2><p>Başvuru için duyuruda gösterilen resmî bağlantıyı kullanın. Kimlik doğrulama gerekiyorsa yalnızca resmî Kariyer Kapısı veya <a href="https://www.turkiye.gov.tr/" target="_blank" rel="noopener noreferrer">e-Devlet Kapısı</a> alan adlarında işlem yapın. Şifrenizi KamuPusula'ya veya başka bir üçüncü tarafa vermeyin. Başvuru sırasında istenen alanları duyurudaki bilgilerle karşılaştırarak doldurun; yanlış veya eksik beyanın sonuçları olabilir.</p>
<h2>5. Başvuruyu gönderin ve durumunu doğrulayın</h2><p>Formu doldurmak tek başına başvurunun tamamlandığını göstermez. Sistem son onay, başvuruyu gönder veya benzeri bir işlem isteyebilir. Gönderimden sonra başvuru listesinde ilgili pozisyonun göründüğünü ve durum bilgisinin tamamlandığını kontrol edin. Sistem başvuru numarası veya alındı belgesi veriyorsa güvenli bir yerde saklayın. Başvuru süresi bitmeden önce eksik veya hatalı alanları düzeltmek için duyurudaki kuralları takip edin.</p>
<h2>6. Duyuru ve değerlendirme değişikliklerini izleyin</h2><p>Başvuru sonrasında kurumun duyurularını ve Kariyer Kapısı üzerindeki başvuru durumunu kontrol etmeyi sürdürün. Ön değerlendirme, sınav, sözlü değerlendirme, belge teslimi veya sonuç takvimi her ilanda aynı değildir. Bir başka kurumun geçmişte uyguladığı yöntemin bu ilan için de geçerli olduğunu varsaymayın. Değerlendirme aşamaları ve itiraz süresi yalnızca ilgili duyuruda açıklandığı şekilde yürütülür.</p>
<h2>Başvuru öncesi kısa kontrol listesi</h2><ol><li>İlanın kurumunu, unvanını ve güncel sürümünü doğruladım.</li><li>Genel ve özel şartların tamamını okudum.</li><li>Diploma, KPSS ve diğer belgelerimi şartlarla karşılaştırdım.</li><li>Son başvuru tarihini ve saatini not ettim.</li><li>Resmî başvuru adresini kullandım ve gönderim sonrası durumu kontrol ettim.</li></ol>
<h2>Güvenlik ve önemli sınırlar</h2><p>KamuPusula, Kariyer Kapısı'nın işletmecisi değildir ve aday adına başvuru yapmaz. Hiçbir başvuru, mülakat veya atama garantisi vermez. Başvuru için kişisel hesaba para göndermenizi isteyenlere, şifrenizi veya doğrulama kodunuzu talep eden kişilere itibar etmeyin. İlan koşulları veya başvuru ekranı arasında çelişki varsa ilgili kurumdan resmî açıklama alın.</p>
<h2>Resmî başvuru kaynakları</h2><ul><li><a href="https://kariyerkapisi.gov.tr/isealim" target="_blank" rel="noopener noreferrer">Kariyer Kapısı – Kamu İşe Alım</a>: ilan arama ve duyuru ayrıntıları.</li><li><a href="https://www.turkiye.gov.tr/" target="_blank" rel="noopener noreferrer">e-Devlet Kapısı</a>: kurumun yönlendirdiği kimlik doğrulama ve kamu hizmetleri.</li><li><a href="/ilan-okuma-ve-uygunluk-kontrolu/">İlan okuma ve uygunluk kontrol rehberi</a>: koşulları belge ve puanlarla karşılaştırma.</li><li><a href="/ilan-dogrulama/">İlan doğrulama ilkeleri</a>: kaynak ve güncellik kontrolü.</li></ul>""",["kariyer kapısı","kamu işe alım","personel alımı başvuru"],"/ilanlar/"),
    ]
    for guide in original_guides:
        guide_paths.append(publish_guide(*guide))
    thin_overlap_paths = {"/lise-mezunu-kamu-personel-alimi/", "/onlisans-mezunu-memur-alimi/", "/lisans-mezunu-memur-alimi/"}
    for guide in guides:
        published_path = publish_guide(*guide)
        if published_path in thin_overlap_paths:
            # Keep legacy pages usable, but avoid indexing near-duplicate pages.
            page_file = OUT / published_path.strip("/") / "index.html"
            page_html = page_file.read_text(encoding="utf-8")
            page_html = page_html.replace('<meta name="robots" content="index,follow">', '<meta name="robots" content="noindex,follow">', 1)
            page_file.write_text(page_html, encoding="utf-8")
        else:
            guide_paths.append(published_path)

    qualification_code_guide = """
<p>ÖSYM merkezi yerleştirme kılavuzlarında bir kadronun yanında görülen nitelik kodları, adayın öğrenim düzeyi yanında taşıması gereken özel koşulları da belirleyebilir. Kodun anlamını eski bir forum mesajından veya başka bir dönemin listesinden çıkarmak risklidir. Her tercih döneminde yayımlanan güncel kılavuzun açıklama bölümünü esas alın.</p>
<h2>Nitelik kodu neyi anlatır?</h2>
<p>Nitelik kodu, kadro için aranan şartların kılavuzda standart biçimde gösterilmesine yardımcı olur. Bir kod mezuniyet programını, birden fazla kod birlikte öğrenim ve ek koşulları, başka bir kod ise belge, ehliyet, sertifika veya özel bir yeterliliği ifade edebilir. Kodun yanında yazan kısa açıklama tek başına yeterli olmayabilir; kılavuzun kod açıklamaları bölümündeki tam metin okunmalıdır.</p>
<h2>Kodu kontrol etmek için güvenli yöntem</h2>
<ol>
<li><b>Doğru dönemin kılavuzunu açın.</b> Tercih dönemi, kılavuz sürümü ve varsa düzeltme duyurusunun aynı döneme ait olduğunu doğrulayın.</li>
<li><b>Kadro satırını bulun.</b> Kurum, unvan, öğrenim düzeyi, kontenjan ve kadro numarasını birlikte not edin. Benzer unvanlı farklı satırları karıştırmayın.</li>
<li><b>Satırdaki bütün kodları kaydedin.</b> Tek bir kodu seçip diğerlerini atlamayın. Şartlar çoğu zaman birlikte aranır.</li>
<li><b>Her kodun tam açıklamasını okuyun.</b> Açıklamanın tamamını güncel kılavuzdan bulun; arama sonucu veya eski yılın kod listesiyle yetinmeyin.</li>
<li><b>Diploma ve belgelerinizle karşılaştırın.</b> Program adınızı, mezuniyet düzeyinizi ve varsa belge/ehliyet koşullarını resmî kayıtlardaki ifadelerle karşılaştırın.</li>
<li><b>Tereddüt varsa tercih yapmadan sorun.</b> Kod açıklaması ile mezuniyetiniz arasında yorum gerektiren bir durum varsa ÖSYM'nin veya ilgili kurumun resmî açıklamasını alın.</li>
</ol>
<h2>Bir kadro satırı nasıl değerlendirilir?</h2>
<table><thead><tr><th>Kontrol alanı</th><th>Örnek kayıt (temsili)</th><th>Adayın yapacağı kontrol</th></tr></thead><tbody>
<tr><td>Kurum ve unvan</td><td>Kurum A – Büro personeli</td><td>Tercih satırındaki kurum ve unvanın doğru olduğundan emin olun.</td></tr>
<tr><td>Öğrenim düzeyi</td><td>Lisans</td><td>Diplomanızın düzeyi ve programı kılavuzdaki koşulla uyuşmalı.</td></tr>
<tr><td>Nitelik kodları</td><td>Kod X + Kod Y</td><td>İki kodun da güncel kılavuzdaki tam açıklamasını karşılayıp karşılamadığınızı kontrol edin.</td></tr>
<tr><td>Diğer koşullar</td><td>Belge veya özel yeterlilik</td><td>Belgenin geçerlilik tarihi, düzenleyen kurum ve istenen aşama gibi ayrıntıları inceleyin.</td></tr>
</tbody></table>
<p><strong>Önemli:</strong> Tablodaki kurum, kod ve koşullar yalnızca yöntemi anlatmak için oluşturulmuş temsili örneklerdir; gerçek bir ÖSYM kadrosunu veya kod açıklamasını temsil etmez.</p>
<h2>En sık yapılan yorum hataları</h2>
<ul>
<li>Yalnızca bir nitelik koduna bakıp aynı satırdaki diğer kodları gözden kaçırmak.</li>
<li>Önceki tercih döneminin kod açıklamasını yeni kılavuza aynen taşımak.</li>
<li>Benzer bölüm adlarını otomatik olarak eşdeğer kabul etmek.</li>
<li>Bir sertifika veya ehliyet şartının başvuru anında mı, atama aşamasında mı istendiğini kontrol etmemek.</li>
<li>Tercih robotu veya üçüncü taraf sayfanın yorumunu resmî kılavuzun önüne koymak.</li>
</ul>
<h2>Merkezi yerleştirme ile kurumun özel ilanını karıştırmayın</h2>
<p>ÖSYM merkezi yerleştirmesinde tercih kılavuzundaki kadro satırı ve nitelik kodları esas alınır. Kurumların kendi personel alımlarında ise kurumun ilan metni, başvuru ekranı ve ilgili mevzuat belirleyicidir. Bir süreçteki kod veya belge yorumunu diğer sürece doğrudan uygulamayın.</p>
<h2>Resmî kaynaklar</h2>
<ul>
<li><a href="https://www.osym.gov.tr/" target="_blank" rel="noopener noreferrer">ÖSYM resmî sitesi</a>: tercih duyuruları ve güncel kılavuzlar.</li>
<li><a href="https://ais.osym.gov.tr/" target="_blank" rel="noopener noreferrer">ÖSYM Aday İşlemleri Sistemi</a>: adayın kendi tercih ve başvuru işlemleri.</li>
<li><a href="https://www.mevzuat.gov.tr/" target="_blank" rel="noopener noreferrer">Mevzuat Bilgi Sistemi</a>: mevzuat metinlerinin güncel hâli.</li>
</ul>
<p>Tercih yapmadan önce ilgili dönemin kılavuzunu yeniden açın. KamuPusula kodlara ilişkin genel okuma yöntemini açıklar; adayın resmî uygunluk kararını vermez. İlgili adımlar için <a href="/kpss-tercih-rehberi/">merkezi tercih rehberini</a>, <a href="/kpss-merkezi-tercih-adimlari/">tercih işlem adımlarını</a> ve <a href="/ilan-okuma-ve-uygunluk-kontrolu/">ilan uygunluk kontrolünü</a> inceleyin.</p>
"""
    guide_paths.append(publish_guide(
        "/kpss-nitelik-kodu-okuma/",
        "KPSS Tercihlerinde Nitelik Kodu Nasıl Okunur? Adım Adım Rehber",
        "ÖSYM tercih kılavuzundaki nitelik kodlarını, kadro satırlarını ve özel koşulları doğru yorumlamak için kaynaklı aday rehberi.",
        qualification_code_guide,
        ["nitelik kodu", "merkezi tercih", "ÖSYM"],
        "/kpss-tercih-rehberi/"
    ))

    institution_pages = []
    institution_links = []
    year_ago = today_local() - timedelta(days=365)
    for institution_name, current_count in institutions.most_common():
        slug = slugify(institution_name)
        institution_path = "/kurum/" + slug + "/"
        institution_jobs = [j for j in jobs if str(j.get("institution") or "").strip() == institution_name]
        recent_jobs = [j for j in institution_jobs if (parsed_date(j.get("announcement_start_date")) or date.min) >= year_ago]
        recent_jobs.sort(key=lambda j: parsed_date(j.get("announcement_start_date")) or date.min, reverse=True)
        type_counts = Counter((str(j.get("recruitment_type") or "Türü belirtilmemiş").strip() or "Türü belirtilmemiş") for j in recent_jobs)
        type_html = "".join(f'<div class="institution-stat-row"><span>{esc(kind)}</span><b>{count}</b></div>' for kind,count in type_counts.most_common()) or '<p class="muted small">Erişilebilen son 12 aylık kayıtlarda alım türü dağılımı bulunamadı.</p>'
        recent_cards = "".join(job_card(j) for j in recent_jobs[:5])
        recent_html = '<h2>Son 12 ayda görülen ilanlar</h2><div class="job-grid institution-jobs">' + recent_cards + '</div>' if recent_cards else '<h2>Son 12 ayda görülen ilanlar</h2><p>Bu kurum için erişilebilen kayıtlarda son 12 aya ait tarihli ilan bulunamadı.</p>'
        body = f'<div class="institution-profile-stats"><div><strong>{len(recent_jobs)}</strong><span>Son 12 ayda kayıtlı ilan</span></div><div><strong>{current_count}</strong><span>Şu an yayındaki ilan</span></div><div><strong>{len(type_counts)}</strong><span>Farklı alım türü</span></div></div><h2>Alım türlerine göre dağılım</h2><div class="institution-type-list">{type_html}</div>{recent_html}<p class="notice">Bu istatistikler KamuPusula veri tabanında erişilebilen ilan kayıtlarına dayanır. Geçmiş arşiv eksik olabilir; rakamlar kurumun resmî ve eksiksiz yıllık yayın toplamı olarak değerlendirilmemelidir. Kurumun güncel duyurusu ve resmî arşivi esastır.</p><p><a class="button-primary" href="/ilanlar/?q={esc(institution_name)}">Bu kurumun tüm ilanlarını ara →</a></p>'
        institution_title = institution_name + " Personel Alımı: Güncel İlanlar ve Duyurular | KamuPusula"
        institution_description = institution_name + " için KamuPusula kayıtlarında yer alan kamu personel alım ilanlarını, son 12 aylık ilan dağılımını ve erişilebilen güncel duyuruları inceleyin."
        # Thin institution profiles with only one or two recent records remain
        # reachable from the directory, but are not promoted for indexing.
        # Aggregated institution counts and job cards are not original institution
        # profiles. Keep these pages reachable, but noindex until researched copy exists.
        institution_indexable = False
        make_content_page(institution_path, institution_title, institution_description, "kurumlar", body, crumb="Kurumlar", robots="index,follow" if institution_indexable else "noindex,follow", schema={"@context":"https://schema.org","@type":"WebPage","name":institution_title,"description":institution_description,"url":BASE+institution_path,"isPartOf":{"@type":"WebSite","name":"KamuPusula","url":BASE+"/"},"inLanguage":"tr-TR"})
        if institution_indexable:
            institution_pages.append(institution_path)
        institution_links.append((institution_name,current_count,institution_path))
    def institution_icon(name):
        value = fold(name)
        if any(term in value for term in ("bakanlik", "cumhurbaskanligi", "genel mudurluk", "baskanlik", "valilik", "kaymakamlik")):
            icon = "landmark"
        elif "universite" in value or "fakulte" in value or "rektorluk" in value:
            icon = "graduation-cap"
        elif "belediye" in value or "buyuksehir" in value:
            icon = "building-2"
        elif any(term in value for term in ("emniyet", "jandarma", "polis", "sahil guvenlik")):
            icon = "shield-check"
        elif any(term in value for term in ("hastane", "saglik", "tip fakultesi")):
            icon = "heart-pulse"
        else:
            icon = "building"
        return icon_svg(icon)
    institution_directory = '<div class="institution-directory">' + "".join(f'<a class="institution-row" href="{path}"><span class="institution-row-icon" aria-hidden="true">{institution_icon(name)}</span><span class="institution-row-name"><b>{esc(name)}</b></span><strong>{count} yayındaki ilan <span aria-hidden="true">→</span></strong></a>' for name,count,path in institution_links) + '</div><p class="notice">Kurum adları, ilan kaynaklarında yer alan işveren veya duyuruyu yayımlayan birim bilgilerine dayanır. Şirket tüzel kişilikleri için kamu kurumu statüsü ayrıca resmî ilandan doğrulanmalıdır. Kurum geçmişi sayfalarındaki sayılar KamuPusula kayıtlarıyla sınırlıdır.</p>'

    make_content_page("/kurumlar/","Kamu kurumları ve personel alımı yapan işverenler","KamuPusula'da güncel ilanı bulunan kurumları ve her kurumun yayındaki ilan sayısını inceleyin.","kurumlar",institution_directory,robots="noindex,follow")
    editorial_hub = """<p>Kamu personel alım ilanlarında en önemli adım, duyuruyu doğru okumak ve kendi koşullarınızı resmî şartlarla karşılaştırmaktır. Bu rehber merkezi, adayların sık karşılaştığı işlemleri birbirinden ayrı ve uygulanabilir adımlarla açıklar. Her sayfa genel bilgilendirmedir; güncel ilan ve kılavuzun yerine geçmez.</p>
<h2>İlanı anlamak ve uygunluğu kontrol etmek</h2><p>İlan başlığından hareketle karar vermek yerine öğrenim, bölüm, KPSS, yaş, belge ve takvim şartlarını birlikte değerlendirin.</p><ul><li><a href="/ilan-okuma-ve-uygunluk-kontrolu/">Kamu personel ilanı nasıl okunur? Uygunluk kontrol rehberi</a></li><li><a href="/ilan-dogrulama/">İlan kaynağı ve doğrulama ilkeleri</a></li><li><a href="/kamu-ilan-duyurusu-degisiklik-takibi/">Düzeltme, erteleme ve iptal duyuruları nasıl takip edilir?</a></li></ul>
<h2>KPSS ve merkezi tercih süreci</h2><p>Puan türü, öğrenim seviyesi ve nitelik kodları birbirine karıştırılmamalıdır. Döneme ait resmî kılavuzdaki koşullar belirleyicidir.</p><ul><li><a href="/kpss-rehberi/">KPSS P3, P93 ve P94 genel rehberi</a></li><li><a href="/kpss-p3-lisans/">KPSS P3 ve lisans mezunu alımları</a></li><li><a href="/kpss-p93-onlisans/">KPSS P93 ve ön lisans mezunu alımları</a></li><li><a href="/kpss-p94-lise/">KPSS P94 ve ortaöğretim mezunu alımları</a></li><li><a href="/kpss-merkezi-tercih-adimlari/">Merkezi tercih öncesi ve sonrası kontrol listesi</a></li><li><a href="/kpss-tercih-rehberi/">Kılavuz ve nitelik kodları rehberi</a></li><li><a href="/kpss-nitelik-kodu-okuma/">Nitelik kodlarını adım adım okuma rehberi</a></li></ul>
<h2>Başvuru ve belge hazırlığı</h2><p>Başvuru formunu doldurmak, başvurunun tamamlandığı anlamına gelmeyebilir. Belge listesi, yükleme şartları ve son onay adımı ilgili duyurudan kontrol edilmelidir.</p><ul><li><a href="/kamu-personel-alimi-basvuru-rehberi/">Kamu personel alımı başvuru rehberi</a></li><li><a href="/kariyer-kapisi-basvuru-rehberi/">Kariyer Kapısı üzerinden başvuru rehberi</a></li><li><a href="/kamu-ilanlarinda-belge-hazirligi/">Belge hazırlığı, dosya ve kişisel veri güvenliği</a></li></ul>
<h2>KamuPusula nasıl çalışır?</h2><p>Platformun veri toplama sınırlarını, kaynak yaklaşımını ve düzeltme sürecini öğrenin.</p><ul><li><a href="/kamupusula-yayin-ve-dogrulama-ilkeleri/">KamuPusula yayın ve doğrulama ilkeleri</a></li><li><a href="/hakkimizda/">Hakkımızda</a></li><li><a href="/iletisim/">Düzeltme ve geri bildirim gönderin</a></li></ul>
<p class="notice">Bilgiler genel bilgilendirme amacı taşır. İlanın son sürümü, başvuru koşulları ve tarihleri için ilgili kamu kurumunun veya ÖSYM'nin resmî duyurusu esas alınmalıdır.</p>"""
    make_content_page("/rehber-merkezi/","Kamu Personel Adayı Rehber Merkezi","Kamu personel ilanı okuma, KPSS, merkezi tercih, belge hazırlığı ve güvenli başvuru hakkında özgün aday rehberleri.","rehber",editorial_hub)
    privacy_inner = """<p><strong>Son güncelleme: 9 Aralık 2026</strong></p>
<h2>1. Bu politika neyi kapsar?</h2><p>Bu metin, KamuPusula web sitesini ziyaret ettiğinizde işlenen verileri ve kullanılan tarayıcı teknolojilerini açıklar. KamuPusula bağımsız bir kamu personel ilanı bilgilendirme platformudur; resmî kamu kurumu veya işe alım mercii değildir. Android uygulamasındaki üyelik ve profil işlemleri, uygulama içinde gösterilen ilgili açıklamalarla birlikte değerlendirilmelidir.</p>
<h2>2. Site kullanılırken işlenebilen veriler</h2><p>Site güvenliği, kullanım ölçümü ve hizmetin çalışması amacıyla ziyaret edilen sayfa yolu, yönlendiren sitenin alan adı, cihaz kategorisi (mobil, tablet veya masaüstü) ve tarayıcıda oluşturulan rastgele ziyaretçi tanımlayıcısı işlenebilir. Bu ölçüm için ziyaretçi tanımlayıcısı tarayıcının yerel depolama alanında saklanır ve sayfa görüntüleme olayı hizmet altyapısına iletilir.</p>
<p>Favori ilanlar, karşılaştırma seçimleri, görünüm tercihi, filtreler ve başvuru kontrol listesi gibi bazı tercihler cihazınızın tarayıcı depolama alanında tutulabilir. Tarayıcı verilerini temizleyerek bu yerel kayıtları silebilirsiniz.</p>
<p>İletişim formunu kullandığınızda adınız (paylaşırsanız), zorunlu e-posta adresiniz, konu ve mesaj içeriğiniz; talebinizi yanıtlamak ve iletişim geçmişini yönetmek amacıyla KamuPusula'nın yönetim veritabanında saklanır. E-posta adresiniz, talebinizle ilgili yanıt vermek dışında reklam amacıyla kullanılmaz. Mesajlar yalnızca yetkili yönetici panelinden görüntülenebilir ve saklama amacı sona erdiğinde silinebilir.</p>
<h2>3. Çerezler, yerel depolama ve reklamlar</h2><p>Site, temel tercihleri hatırlamak ve kullanım ölçümü yapmak için tarayıcı yerel depolamasından yararlanabilir. Google AdSense reklam hizmeti kullanıldığında Google ve reklam teknolojisi sağlayıcıları reklam gösterimi, sıklık sınırlaması, ölçüm ve uygun olduğu durumlarda kişiselleştirme amacıyla çerez veya benzeri teknolojiler kullanabilir. Bu teknolojilerin kullanımı Google'ın kendi gizlilik ve reklam ayarlarına da tabidir.</p>
<p>Google'ın veri kullanımı hakkında bilgi için <a href="https://policies.google.com/privacy" target="_blank" rel="noopener noreferrer">Google Gizlilik Politikası</a> ve <a href="https://adssettings.google.com/" target="_blank" rel="noopener noreferrer">Google Reklam Ayarları</a> sayfalarını inceleyebilirsiniz. Tarayıcınızdan çerezleri ve yerel depolamayı yönetebilirsiniz; bazı tercihlerin sıfırlanması sitenin belirli özelliklerini etkileyebilir.</p>
<h2>4. Verilerin kullanım amaçları</h2><ul><li>İlan ve site sayfalarını sunmak, arama ve filtreleme özelliklerini çalıştırmak;</li><li>Site performansını, ziyaret yoğunluğunu ve teknik hataları anlamak;</li><li>Kötüye kullanımın önlenmesine ve hizmet güvenliğine yardımcı olmak;</li><li>Google AdSense üzerinden reklam sunulması ve reklam performansının ölçülmesi.</li></ul>
<h2>5. Üçüncü taraf hizmetleri ve bağlantılar</h2><p>Site; barındırma ve API altyapısı, içerik dağıtımı, yazılım kütüphaneleri ve Google reklam hizmetleri gibi üçüncü taraf hizmetlerden yararlanabilir. İlan sayfalarında kamu kurumlarına veya harici kaynaklara bağlantılar bulunabilir. Bu üçüncü taraf sitelerin veri işleme uygulamalarından kendi işletmecileri sorumludur; bağlantıya gitmeden önce ilgili sitenin gizlilik metnini inceleyin.</p>
<h2>6. İlan ve başvuru bilgilerinin niteliği</h2><p>KamuPusula ilanları keşfetmenize yardımcı olur. Bu web sitesi üzerinden kamu kadrosuna başvuru yapılmaz, başvuru ücreti alınmaz ve adaylardan kimlik numarası, parola, banka bilgisi veya başvuru belgesi istenmez. Başvuru işlemlerini yalnızca ilgili kurumun resmî sistemi üzerinden tamamlayın.</p>
<h2>7. Veri güvenliği ve saklama</h2><p>Hizmetin güvenliğini korumak için makul teknik ve idari önlemler uygulanır. Veriler, kullanım amacı ve yürürlükteki mevzuat çerçevesinde gerekli olduğu süre boyunca ilgili hizmet altyapısında tutulabilir. İnternet üzerinden yapılan hiçbir aktarımın mutlak güvenli olduğu garanti edilemez.</p>
<h2>8. Haklarınız ve başvuru</h2><p>Kişisel verilerinizle ilgili bilgi, düzeltme veya silme talebinizi iletmek için <a href="/iletisim/">İletişim ve geri bildirim</a> sayfasındaki kanalı kullanın. Talebinizin değerlendirilebilmesi için ilgili sayfa veya işlem hakkında yeterli açıklama vermeniz istenebilir. Başvuru sırasında gereksiz hassas bilgi veya şifre göndermeyin.</p>
<h2>9. Politika değişiklikleri</h2><p>Site özellikleri, kullanılan hizmetler veya mevzuat değiştiğinde bu politika güncellenebilir. Güncel metin her zaman bu sayfada yayımlanır.</p>
<p><strong>İlgili sayfalar:</strong> <a href="/hakkimizda/">Hakkımızda</a> · <a href="/kullanim-kosullari/">Kullanım koşulları</a> · <a href="/iletisim/">İletişim</a></p>"""
    make_content_page("/gizlilik/","Gizlilik politikası","KamuPusula web sitesinde kullanılan tarayıcı teknolojileri, ziyaret ölçümü, reklamlar ve kişisel veri uygulamaları hakkında açıklama.","",privacy_inner)

    # Remove every thin/overlapping guide from search indexing and the XML sitemap.
    # Keep these pages reachable through internal links for visitors who need them.
    guide_paths = [path for path in guide_paths if path not in nonindexable_guide_paths]

    # Only useful, sufficiently populated city pages are indexable.
    # Sitemap is kept focused: no search query URLs, no thin job pages.
    urls=[]
    for path in indexed_urls:
        urls.append(path)
    for path in ["/","/hakkimizda/","/ilan-dogrulama/","/kullanim-kosullari/","/sss/","/kpss-rehberi/","/kpss-tercih-rehberi/","/kamu-personel-alimi-basvuru-rehberi/","/rehber-merkezi/","/iletisim/","/gizlilik/",preference_robot_path]:
        urls.append(path)
    # Programmatic city/institution/search pages are intentionally not in the sitemap.
    urls.extend(guide_paths)
    # Add a crawlable HTML directory so search engines can discover every canonical page
    # through ordinary links as well as the XML sitemap.
    urls.append("/site-haritasi/")
    unique=list(dict.fromkeys(urls))
    sitemap_items = []
    for route in unique:
        if route == "/site-haritasi/":
            continue
        if route == "/":
            label = "Ana sayfa"
        elif route == "/ilanlar/":
            label = "Güncel kamu personel ilanları"
        else:
            label = route.strip("/").replace("/", " ").replace("-", " ").replace("_", " ").title()
        sitemap_items.append(f'<li><a href="{esc(route)}">{esc(label)}</a></li>')
    sitemap_inner = (
        '<h2>KamuPusula sayfaları</h2>'
        '<p>Yayın ilkeleri, başvuru rehberleri, KPSS açıklamaları ve kullanıcı yardımcılarına buradan ulaşabilirsiniz.</p>'
        '<ul class="html-sitemap-list">' + "".join(sitemap_items) + '</ul>'
    )
    make_content_page(
        "/site-haritasi/",
        "Site haritası",
        "KamuPusula üzerindeki güncel kamu personel ilanları, kurum sayfaları, şehir sayfaları ve başvuru rehberleri.",
        "",
        sitemap_inner,
        crumb="Site haritası",
    )
    # Fail the build rather than publish sitemap entries that point to missing files.
    missing_sitemap_pages = []
    for route in unique:
        relative = route.strip("/")
        target = (OUT / relative / "index.html") if (not relative or route.endswith("/")) else (OUT / relative)
        if not target.is_file():
            missing_sitemap_pages.append(route)
    if missing_sitemap_pages:
        raise RuntimeError("Sitemap içinde dosyası bulunmayan sayfalar var: " + ", ".join(missing_sitemap_pages[:30]))

    # Audit every first-party link emitted in the generated HTML. Query strings
    # are ignored because filtered searches resolve to their base route.
    broken_internal_links = set()
    for html_file in OUT.rglob("*.html"):
        source_html = html_file.read_text(encoding="utf-8")
        for match in re.finditer(r'''href=["'](/[^"']*)["']''', source_html, flags=re.I):
            route = re.split(r"[?#]", match.group(1), maxsplit=1)[0]
            relative = route.lstrip("/")
            target = OUT / relative if relative else OUT / "index.html"
            if target.is_dir() or (not target.exists() and not Path(relative).suffix):
                target = target / "index.html"
            if route == "/site.webmanifest":
                continue  # Generated immediately after this validation block.
            if not target.is_file():
                broken_internal_links.add(route)
    if broken_internal_links:
        raise RuntimeError("Bozuk site içi bağlantılar bulundu: " + ", ".join(sorted(broken_internal_links)[:40]))

    all_modified = [job_modified_date(j) for j in jobs]
    all_modified = [d for d in all_modified if d]
    if all_modified:
        latest_modified = max(all_modified)
        url_lastmod["/"] = latest_modified
        url_lastmod["/ilanlar/"] = latest_modified
    sitemap='<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'+"".join(
        f'  <url><loc>{esc(BASE+u)}</loc>{("<lastmod>"+url_lastmod[u].isoformat()+"</lastmod>") if u in url_lastmod else ""}</url>\n'
        for u in unique
    )+"</urlset>\n"
    (OUT/"sitemap.xml").write_text(sitemap,encoding="utf-8")
    (OUT/"robots.txt").write_text("User-agent: *\nAllow: /\nDisallow: /*?*\nSitemap: "+BASE+"/sitemap.xml\n",encoding="utf-8")
    (OUT/"ads.txt").write_text("google.com, pub-6778423087693284, DIRECT, f08c47fec0942fa0\n",encoding="utf-8")
    missing_body = page_hero("Sayfa bulunamadı","Aradığınız sayfa kaldırılmış veya adresi değişmiş olabilir.","/404.html") + '<main class="container"><div class="prose"><p>Güncel ilanlara dönerek aradığınız fırsatı bulabilirsiniz.</p><a class="button-primary" href="/ilanlar/">Güncel ilanlara git →</a></div></main>'
    (OUT/"404.html").write_text(shell("Sayfa bulunamadı | KamuPusula","Aradığınız sayfa bulunamadı. Güncel kamu personel ilanlarına göz atın.","/404.html",missing_body,robots="noindex,follow"),encoding="utf-8")
    manifest={"name":"KamuPusula","short_name":"KamuPusula","start_url":"/","display":"standalone","background_color":"#f5f7fb","theme_color":"#143b83","lang":"tr"}
    (OUT/"site.webmanifest").write_text(json.dumps(manifest,ensure_ascii=False),encoding="utf-8")
    print(json.dumps({"status":"ok","active_listings":len(jobs),"detail_pages":detail_count,"indexable_job_pages":sum(1 for j in jobs if job_indexable(j)),"city_pages":len(city_pages),"sitemap_urls":len(unique),"excluded_expired_or_cancelled":excluded_jobs,"output":str(OUT)},ensure_ascii=False),flush=True)

if __name__=="__main__":
    main()