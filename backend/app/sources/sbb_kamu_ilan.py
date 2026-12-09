"""Normalization helpers for SBB Kamu İlan browser-captured records."""
from __future__ import annotations

import html
import re
from datetime import date, datetime, timezone
from urllib.parse import urlsplit

SOURCE_NAME = "SBB Kamu İlan"
SOURCE_HOST = "kamuilan.sbb.gov.tr"


def _text(value: object, limit: int = 80000) -> str:
    value = html.unescape(str(value or "")).replace("\xa0", " ")
    value = re.sub(r"[ \t]+", " ", value)
    value = re.sub(r"\n[ \t]+", "\n", value)
    value = re.sub(r"\n{3,}", "\n\n", value)
    return value.strip()[:limit]


def _official_url(value: object, detail: bool = False) -> str:
    raw = str(value or "").strip()
    parsed = urlsplit(raw)
    if parsed.scheme != "https" or (parsed.hostname or "").lower() != SOURCE_HOST:
        raise ValueError("Kaynak adresi SBB Kamu İlan portalına ait değil")
    if detail and not parsed.path.lower().endswith("ilandetay.aspx"):
        raise ValueError("İlan ayrıntı adresi beklenen SBB sayfası değil")
    if parsed.username or parsed.password:
        raise ValueError("Kimlik bilgisi içeren kaynak adresi kabul edilmez")
    return raw[:2000]


def _date_near(text: str, labels: tuple[str, ...]) -> str | None:
    months = {"ocak": 1, "şubat": 2, "mart": 3, "nisan": 4, "mayıs": 5,
              "haziran": 6, "temmuz": 7, "ağustos": 8, "eylül": 9,
              "ekim": 10, "kasım": 11, "aralık": 12}
    for label in labels:
        match = re.search(
            rf"(?:{label})\s*[:：-]?\s*(\d{{1,2}}[./-]\d{{1,2}}[./-]20\d{{2}}|\d{{1,2}}\s+[a-zçğıöşü]+\s+20\d{{2}})",
            text, re.I,
        )
        if not match:
            continue
        raw = match.group(1)
        numeric = re.fullmatch(r"(\d{1,2})[./-](\d{1,2})[./-](20\d{2})", raw)
        named = re.fullmatch(r"(\d{1,2})\s+([a-zçğıöşü]+)\s+(20\d{2})", raw, re.I)
        try:
            if numeric:
                day, month, year = map(int, numeric.groups())
                return date(year, month, day).isoformat()
            if named and named.group(2).casefold() in months:
                return date(int(named.group(3)), months[named.group(2).casefold()],
                            int(named.group(1))).isoformat()
        except ValueError:
            return None
    return None


def _label_value(text: str, labels: tuple[str, ...]) -> str | None:
    for label in labels:
        match = re.search(rf"(?:^|\n)\s*(?:{label})\s*[:：-]\s*([^\n]+)", text, re.I)
        if match:
            value = match.group(1).strip(" -:;")
            if value and len(value) <= 500:
                return value
    return None


def normalize_sbb_record(record: dict) -> dict:
    if not isinstance(record, dict):
        raise ValueError("Kayıt nesne olmalıdır")
    source_url = _official_url(record.get("source_url"), detail=True)
    title = _text(record.get("title"), 240)
    raw_text = _text(record.get("text") or record.get("description"))
    pdf_text = _text(record.get("pdf_text"), 60000)
    combined = "\n\n".join(part for part in (raw_text, pdf_text) if part)
    if not title:
        title = _label_value(combined, (r"İlan\s*Başlığı", r"İlan\s*Adı", r"Başlık")) or ""
    if len(title) < 3:
        raise ValueError("İlan başlığı sayfadan okunamadı")

    institution = _text(record.get("institution"), 180)
    if not institution:
        institution = _label_value(combined, (r"Kurum\s*Adı", r"İlan\s*Sahibi", r"Kurum", r"İdare")) or "Belirtilmemiş"

    position = _label_value(combined, (r"Kadro\s*/?\s*Pozisyon", r"Unvan", r"Pozisyon", r"Kadro"))
    positions = [position] if position else []
    if not positions:
        matches = re.findall(r"(?im)^\s*(?:Unvan|Kadro adı|Pozisyon adı)\s*[:：-]\s*([^\n]{2,160})", combined)
        positions = list(dict.fromkeys(x.strip() for x in matches))[:100]

    start = _date_near(combined, (r"Başvuru\s*Başlangıç(?:\s*Tarihi)?", r"Başvuruların\s*Başlangıç(?:\s*Tarihi)?"))
    end = _date_near(combined, (r"Son\s*Başvuru(?:\s*Tarihi)?", r"Başvuru\s*Bitiş(?:\s*Tarihi)?", r"Başvuruların\s*Bitiş(?:\s*Tarihi)?"))
    published = _date_near(combined, (r"İlan\s*Tarihi", r"Yayın\s*Tarihi", r"Yayımlanma\s*Tarihi"))

    score_types = sorted(set(x.upper() for x in re.findall(r"\bKPSS\s*(P\d{1,3})\b", combined, re.I)))
    min_score = None
    score_match = re.search(
        r"(?:en az|asgari|minimum)\s*(\d{2,3})(?:[,.]\d+)?\s*(?:KPSS\s*)?(?:puan)?|KPSS[^\n]{0,90}?\b(\d{2,3})\s*puan",
        combined, re.I,
    )
    if score_match:
        value = next((v for v in score_match.groups() if v), None)
        if value and 0 <= int(value) <= 100:
            min_score = int(value)

    education = []
    for label, pattern in (
        ("Lise / Ortaöğretim", r"lise|ortaöğretim"),
        ("Ön lisans", r"ön\s*lisans|önlisans"),
        ("Lisans", r"lisans"),
        ("Yüksek lisans", r"yüksek\s*lisans"),
        ("Doktora", r"doktora"),
    ):
        if re.search(pattern + r".{0,60}(?:mezun|diploma|öğrenim)", combined, re.I):
            education.append(label)

    age_min = age_max = None
    age = re.search(r"(\d{1,2})\s*[-–]\s*(\d{1,2})\s*yaş", combined, re.I)
    if age:
        age_min, age_max = int(age.group(1)), int(age.group(2))
    else:
        max_age = re.search(r"(\d{1,2})\s*yaşını\s*(?:doldurmamış|bitirmemiş)", combined, re.I)
        if max_age:
            age_max = int(max_age.group(1)) - 1

    city = _label_value(combined, (r"Görev\s*Yeri", r"Çalışma\s*Yeri", r"İl\s*/?\s*İlçe", r"İl", r"Şehir"))
    department_lines = []
    for line in combined.splitlines():
        if re.search(r"(bölümünden|programından|alanından|mezuniyet şartı|mezunu olmak)", line, re.I):
            cleaned = line.strip()
            if 8 <= len(cleaned) <= 500 and cleaned not in department_lines:
                department_lines.append(cleaned)
    department = " | ".join(department_lines[:12]) or None

    pdf_url = record.get("pdf_url")
    if pdf_url:
        parsed_pdf = urlsplit(str(pdf_url))
        if parsed_pdf.scheme != "https" or not parsed_pdf.hostname or parsed_pdf.username or parsed_pdf.password:
            pdf_url = None
        else:
            pdf_url = str(pdf_url)[:2000]

    vacancy_count = None
    count_match = re.search(
        r"(?:toplam\\s+kontenjan|kontenjan|alınacak\\s+personel\\s+sayısı|toplam\\s+personel\\s+sayısı)\\s*[:：-]?\\s*(\\d{1,5})",
        combined, re.I,
    )
    if count_match and 1 <= int(count_match.group(1)) <= 100000:
        vacancy_count = int(count_match.group(1))

    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    rules = {
        "kpss_required": "Evet" if re.search(r"KPSS", combined, re.I) else "Belirtilmemiş",
        "kpss_score_types": score_types,
        "kpss_min_score": min_score,
        "education_levels": education,
        "departments": department_lines[:30],
        "age_min": age_min,
        "age_max": age_max,
        "extraction_source": "SBB ilan metni" + (" + PDF metni" if pdf_text else ""),
        "field_completeness": {
            "institution": institution != "Belirtilmemiş",
            "position": bool(positions),
            "application_dates": bool(start or end),
            "education": bool(education),
            "kpss": bool(score_types or min_score is not None),
            "city": bool(city),
            "department": bool(department),
            "age": bool(age_min is not None or age_max is not None),
            "pdf_text_extracted": bool(pdf_text),
        },
    }
    return {
        "title": title,
        "institution": institution,
        "description": combined[:80000] or "İlan ayrıntı metni tarayıcıdan alınamadı.",
        "source_url": source_url,
        "source_name": SOURCE_NAME,
        "last_checked_at": now,
        "announcement_start_date": published,
        "application_start_date": start,
        "application_end_date": end,
        "deadline": end,
        "city": city,
        "positions": positions,
        "eligibility_rules": rules,
        "recruitment_type": (
            "Sözleşmeli personel" if re.search(r"\b4\s*/?\s*B\b|sözleşmeli personel", combined, re.I)
            else "İşçi" if re.search(r"\bişçi\b", combined, re.I)
            else "Memur" if re.search(r"\bmemur\b", combined, re.I) else None
        ),
        "vacancy_count": vacancy_count,
        "application_method": None,
        "pdf_url": pdf_url,
    }
