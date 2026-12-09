"""Kamu1 public recruitment-news collector.

Collects listing links and extracts factual recruitment fields from article pages.
It does not republish source prose: descriptions are rebuilt as concise factual summaries.
"""
import html
import json
import re
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from html.parser import HTMLParser
from urllib.parse import urljoin, urlparse, parse_qs
from urllib.request import Request, build_opener

BASE_URL = "https://www.kamu1.net/kategori/kamu-alimlari"
HOSTS = {"www.kamu1.net", "kamu1.net"}
SOURCE_NAME = "Kamu1"
MAX_PAGES = 20
MAX_ARTICLES = 500
_LAST_STATUS = {}


class _Page(HTMLParser):
    BLOCKS = {"h1", "h2", "h3", "h4", "p", "li", "td", "th", "dt", "dd"}
    SKIP = {"script", "style", "noscript", "svg", "iframe", "template"}
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.links, self.blocks = [], []
        self.href = None
        self.link_text = []
        self.tag = None
        self.parts = []
        self.skip_depth = 0
    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if self.skip_depth:
            if tag in self.SKIP: self.skip_depth += 1
            return
        if tag in self.SKIP:
            self.skip_depth = 1
            self._flush_block(); self._flush_link()
            return
        if tag == "a":
            self._flush_link()
            self.href, self.link_text = attrs.get("href"), []
        if tag in self.BLOCKS:
            self._flush_block()
            self.tag, self.parts = tag, []
    def handle_endtag(self, tag):
        if self.skip_depth:
            if tag in self.SKIP: self.skip_depth -= 1
            return
        if tag == "a": self._flush_link()
        if self.tag == tag: self._flush_block()
    def handle_data(self, data):
        if self.skip_depth: return
        if self.href is not None: self.link_text.append(data)
        if self.tag is not None: self.parts.append(data)
    def close(self):
        super().close()
        self._flush_link(); self._flush_block()
    def _flush_link(self):
        if self.href:
            self.links.append((self.href, " ".join(" ".join(self.link_text).split())))
        self.href, self.link_text = None, []
    def _flush_block(self):
        value = " ".join(" ".join(self.parts).split())
        if value: self.blocks.append((self.tag, value))
        self.tag, self.parts = None, []


def _get(url, timeout=18, limit=4_000_000):
    parsed = urlparse(url)
    if parsed.scheme != "https" or parsed.hostname not in HOSTS or parsed.username or parsed.password:
        raise ValueError("Yalnızca Kamu1 HTTPS sayfaları okunabilir")
    request = Request(url, headers={
        "User-Agent": "KamuPusula/1.0 (+public recruitment listing index)",
        "Accept": "text/html,application/xhtml+xml",
        "Accept-Language": "tr-TR,tr;q=0.9",
    })
    with build_opener().open(request, timeout=timeout) as response:
        final = urlparse(response.geturl())
        if response.status != 200 or final.scheme != "https" or final.hostname not in HOSTS:
            raise RuntimeError("Kamu1 sayfası güvenli kaynak doğrulamasından geçmedi")
        if "html" not in response.headers.get("Content-Type", "").lower():
            raise RuntimeError("Kamu1 yanıtı HTML değil")
        raw = response.read(limit + 1)
    if len(raw) > limit:
        raise ValueError("Kamu1 sayfası boyut sınırını aştı")
    return raw.decode("utf-8", "replace")


def _article_url(url):
    p = urlparse(url)
    return p.scheme == "https" and p.hostname in HOSTS and p.path not in ("", "/") and not p.path.startswith(("/kategori/", "/etiket/", "/yazar/"))


def _date(value):
    value = html.unescape(str(value or ""))
    m = re.search(r"\b(20\d{2})[-/.](\d{1,2})[-/.](\d{1,2})\b", value)
    if m:
        y, mo, d = map(int, m.groups())
    else:
        m = re.search(r"\b(\d{1,2})[./-](\d{1,2})[./-](20\d{2})\b", value)
        if m:
            d, mo, y = map(int, m.groups())
        else:
            months = {"ocak":1,"şubat":2,"mart":3,"nisan":4,"mayıs":5,"haziran":6,"temmuz":7,"ağustos":8,"eylül":9,"ekim":10,"kasım":11,"aralık":12}
            m = re.search(r"\b(\d{1,2})\s+([a-zçğıöşü]+)\s+(20\d{2})\b", value, re.I)
            if not m or m.group(2).casefold() not in months: return None
            d, mo, y = int(m.group(1)), months[m.group(2).casefold()], int(m.group(3))
    try: return datetime(y, mo, d).date().isoformat()
    except ValueError: return None


def _pick(text, patterns, cast=None):
    for pattern in patterns:
        m = re.search(pattern, text, re.I | re.S)
        if m:
            value = re.sub(r"\s+", " ", m.group(1)).strip(" :;,.\n")
            if value:
                return cast(value) if cast else value
    return None


def _read_pdf_text(url):
    """Extract selectable text from a bounded HTTPS PDF; OCR is explicitly reported as unavailable."""
    from io import BytesIO
    from pypdf import PdfReader
    parsed = urlparse(str(url or ""))
    if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password:
        raise ValueError("PDF adresi güvenli HTTPS olmalı")
    if parsed.hostname not in HOSTS and not (parsed.hostname.endswith(".gov.tr") or parsed.hostname.endswith(".edu.tr")):
        raise ValueError("PDF alan adı izin verilen resmî kaynaklarla sınırlı")
    request = Request(url, headers={"User-Agent":"KamuPusula/1.0 (+public recruitment listing index)", "Accept":"application/pdf,*/*;q=0.5"})
    with build_opener().open(request, timeout=20) as response:
        final = urlparse(response.geturl())
        final_host = (final.hostname or "").lower()
        final_allowed = final_host in HOSTS or final_host.endswith(".gov.tr") or final_host == "gov.tr" or final_host.endswith(".edu.tr") or final_host == "edu.tr"
        if response.status != 200 or final.scheme != "https" or not final_allowed or final.port not in (None, 443):
            raise RuntimeError("PDF yönlendirmesi izin verilen HTTPS kaynaklarında kalmadı")
        raw = response.read(8_000_001)
    if len(raw) > 8_000_000 or not raw.startswith(b"%PDF-"):
        raise ValueError("PDF geçersiz veya 8 MB sınırını aşıyor")
    reader = PdfReader(BytesIO(raw), strict=False)
    extracted = "\n".join((page.extract_text() or "") for page in reader.pages[:25])
    return extracted[:60000].strip()


def _extract_article(url, label=""):
    raw = _get(url)
    parser = _Page(); parser.feed(raw); parser.close()
    blocks = parser.blocks
    text = "\n".join(value for _, value in blocks)
    pdf_url = next((urljoin(url, href) for href, label_text in parser.links
                    if href and urlparse(urljoin(url, href)).scheme == "https"
                    and urlparse(urljoin(url, href)).path.casefold().endswith(".pdf")), None)
    pdf_text = ""
    pdf_error = None
    if pdf_url:
        try:
            pdf_text = _read_pdf_text(pdf_url)
            if pdf_text:
                text += "\n" + pdf_text
        except Exception as exc:
            pdf_error = f"{type(exc).__name__}: {str(exc)[:180]}"
    title = next((v for tag, v in blocks if tag == "h1"), None) or label or "Kamu personel alım ilanı"
    title = title[:240]
    institution = _pick(text, [
        r"(?:Kurum|İdare|İşveren)\s*[:：]\s*([^\n]{3,180})",
        r"^([A-ZÇĞİÖŞÜ][^\n]{2,120}(?:Bakanlığı|Başkanlığı|Üniversitesi|Belediyesi|Genel Müdürlüğü|Kalkınma Ajansı|İl Özel İdaresi|Genel Sekreterliği|Müdürlüğü))"
    ])
    if not institution:
        institution = next((v for _, v in blocks if re.search(r"(?:Bakanlığı|Başkanlığı|Üniversitesi|Belediyesi|Genel Müdürlüğü)", v, re.I) and len(v) < 180), None)
    start = _pick(text, [r"Başvuru(?:lar)?(?: başlangıç)?(?: tarihi)?\s*[:：]\s*([^\n]{4,50})"])
    end = _pick(text, [r"(?:Son başvuru|Başvuru bitiş)(?: tarihi)?\s*[:：]\s*([^\n]{4,50})"])
    if not end:
        end = _pick(text, [r"son başvuru[^\n]{0,30}?((?:\d{1,2}[./-]\d{1,2}[./-]20\d{2})|(?:\d{1,2}\s+[a-zçğıöşü]+\s+20\d{2}))"])
    start_date, end_date = _date(start), _date(end)
    score_types = sorted(set("P" + x for x in re.findall(r"\bKPSS\s*P\s*(\d{1,3})\b", text, re.I)))
    # Keep a single eligibility threshold only when the article states one.
    # Multiple scores usually belong to different positions and must not be
    # collapsed into one misleading minimum.
    kpss_thresholds = sorted({
        int(value) for line in text.splitlines() if re.search(r"KPSS", line, re.I)
        for value in re.findall(r"(?:en az|asgari|minimum)\s*(\d{2,3})", line, re.I)
    })
    minimum = kpss_thresholds[0] if len(kpss_thresholds) == 1 else None
    age_min = _pick(text, [r"(?:en az|asgari)\s*(\d{1,2})\s*yaş", r"(\d{1,2})\s*yaşını tamamlamış"])
    age_max = _pick(text, [r"(?:en fazla|azami|üst yaş sınırı)\s*(\d{1,2})\s*yaş", r"(\d{1,2})\s*yaşını doldurmamış"])
    education = []
    for label_value, pattern in (("lise", r"lise|ortaöğretim"), ("ön lisans", r"ön\s*lisans"), ("lisans", r"lisans")):
        if re.search(pattern, text, re.I): education.append(label_value)
    cities = ["Adana","Adıyaman","Afyonkarahisar","Ağrı","Aksaray","Amasya","Ankara","Antalya","Ardahan","Artvin","Aydın","Balıkesir","Bartın","Batman","Bayburt","Bilecik","Bingöl","Bitlis","Bolu","Burdur","Bursa","Çanakkale","Çankırı","Çorum","Denizli","Diyarbakır","Edirne","Elazığ","Erzincan","Erzurum","Eskişehir","Gaziantep","Giresun","Gümüşhane","Hakkâri","Hatay","Iğdır","Isparta","İstanbul","İzmir","Kahramanmaraş","Karabük","Karaman","Kars","Kastamonu","Kayseri","Kırıkkale","Kırklareli","Kırşehir","Kilis","Kocaeli","Konya","Kütahya","Malatya","Manisa","Mardin","Mersin","Muğla","Muş","Nevşehir","Niğde","Ordu","Osmaniye","Rize","Sakarya","Samsun","Siirt","Sinop","Sivas","Şanlıurfa","Şırnak","Tekirdağ","Tokat","Trabzon","Tunceli","Uşak","Van","Yalova","Yozgat","Zonguldak"]
    city_hits = [c for c in cities if re.search(r"\b" + re.escape(c) + r"\b", text, re.I)]
    vacancy = _pick(text, [r"(\d[\d.]*)\s+(?:kişi|personel|kadro|işçi)\s+al", r"toplam\s+(\d[\d.]*)\s+(?:kişi|personel|kadro)"], lambda x: int(x.replace(".","")))
    role_mentioned = bool(re.search(
        r"\b(?:personel|memur|işçi|zabıta|itfaiye(?: eri)?|mühendis|uzman(?: yardımcısı| erbaş)?|kontrolör|stajyer|polis|jandarma|sağlıkçı|öğretim üyesi|öğretim elemanı|tekniker|teknisyen|şoför|büro personeli|destek personeli|servis personeli|pasta ustası|güvenlik görevlisi|temizlik görevlisi)\b",
        text, re.I))
    recruitment_action = bool(re.search(
        r"\b(?:alacak|alıyor|alınacak|alımı|alımına|alım yapılacak|istihdam edecek|başvuru|başvurular|başvuruları|başvurularını|kadro|kontenjan)\b",
        text, re.I))
    specific_detail = bool(vacancy is not None or start_date or end_date or score_types
                           or kpss_thresholds or age_min or age_max or education)
    generic_title = bool(re.search(r"maaş|hesaplama|takvim|açıklama|akademi|aday|sınav|sonuç|duyuru", title, re.I))
    # Category sidebars and general news often contain recruitment words.
    # Only keep articles that identify a job family, an actual hiring action,
    # and at least one concrete vacancy/eligibility/date detail.
    if not (role_mentioned and recruitment_action and specific_detail):
        return None
    if generic_title and vacancy is None:
        return None
    recruitment_type = next((v for k,v in (("sözleşmeli","Sözleşmeli Personel"),("sürekli işçi","İşçi"),("işçi","İşçi"),("memur","Memur"),("öğretim elemanı","Akademik Personel")) if k in text.casefold()), "Personel Alımı")
    official_url = next((urljoin(url, href) for href, label_text in parser.links
                          if href and urlparse(urljoin(url, href)).scheme == "https"
                          and ((urlparse(urljoin(url, href)).hostname or "").lower().rstrip(".") == "gov.tr"
                               or (urlparse(urljoin(url, href)).hostname or "").lower().rstrip(".").endswith(".gov.tr")
                               or (urlparse(urljoin(url, href)).hostname or "").lower().rstrip(".") == "edu.tr"
                               or (urlparse(urljoin(url, href)).hostname or "").lower().rstrip(".").endswith(".edu.tr"))
                          and ("resm" in label_text.casefold() or "kurum" in label_text.casefold() or "ilan" in label_text.casefold())), None)
    rules = {}
    if score_types: rules["kpss_score_types"] = score_types
    if minimum is not None: rules["kpss_min_score"] = minimum
    elif kpss_thresholds: rules["kpss_min_scores_mentioned"] = kpss_thresholds
    if education: rules["education_levels"] = education
    if age_min: rules["age_min"] = int(age_min)
    if age_max: rules["age_max"] = int(age_max)
    if city_hits: rules["cities_mentioned"] = city_hits
    # Create an original, factual abstract rather than copying the publisher's article text.
    parts = []
    if institution: parts.append(f"{institution} için {title.lower()} duyurusu.")
    if vacancy is not None: parts.append(f"İlanda belirtilen toplam kontenjan {vacancy} kişidir.")
    if score_types: parts.append("KPSS puan türleri: " + ", ".join(score_types) + ".")
    if minimum is not None: parts.append(f"Metinde belirtilen asgari KPSS puanı {minimum}.")
    elif kpss_thresholds: parts.append("Metinde farklı pozisyonlara ait KPSS eşikleri var: " + ", ".join(map(str, kpss_thresholds)) + "; pozisyon bazında resmî ilandan kontrol edilmelidir.")
    if education: parts.append("Eğitim düzeyleri: " + ", ".join(education) + ".")
    if city_hits: parts.append("Metinde geçen görev yeri/şehirler: " + ", ".join(city_hits[:12]) + ".")
    if start_date or end_date: parts.append(f"Başvuru takvimi: {start_date or 'belirtilmemiş'} – {end_date or 'belirtilmemiş'}.")
    parts.append("Yaş, bölüm ve belge şartları pozisyon bazında resmî ilan metninden doğrulanmalıdır.")
    summary = " ".join(parts)
    return {
        "title": title, "institution": institution or "Kurum bilgisi doğrulanamadı",
        "description": summary, "source_url": url, "source_reference_url": url,
        "source_name": SOURCE_NAME, "official_url": official_url, "pdf_url": pdf_url,
        "eligibility_rules": rules, "city": city_hits[0] if len(city_hits) == 1 else None,
        "deadline": end_date, "announcement_start_date": None,
        "application_start_date": start_date, "application_end_date": end_date,
        "positions": [], "recruitment_type": recruitment_type, "vacancy_count": vacancy,
        "application_method": official_url, "last_checked_at": datetime.now(timezone.utc).isoformat(),
        "content_origin": "original_factual_summary", "source_article_title": title,
        "pdf_text_extracted": bool(pdf_text), "pdf_extraction_error": pdf_error,
        "ocr_required": bool(pdf_url and not pdf_text),
    }


def fetch_kamu1_announcements(progress_callback=None, max_articles=MAX_ARTICLES):
    max_articles = max(1, min(MAX_ARTICLES, int(max_articles)))
    html_page = _get(BASE_URL)
    parser = _Page(); parser.feed(html_page); parser.close()
    links, seen = [], set()
    for href, label in parser.links:
        if not href: continue
        url = urljoin(BASE_URL, href)
        if _article_url(url) and url not in seen and re.search(
                r"alım|alacak|personel|memur|işçi|başvuru|ilan", label + " " + url, re.I):
            seen.add(url); links.append((url, label))
    links = links[:max_articles]
    if not links:
        raise RuntimeError("Kamu1 ilan kategorisinde haber bağlantısı bulunamadı")
    rows = [None] * len(links)
    errors = []
    if progress_callback:
        progress_callback({"stage":"listing","progress":15,"completed":len(links),"total":len(links),"found":len(links)})
    with ThreadPoolExecutor(max_workers=5) as pool:
        futures = {pool.submit(_extract_article, url, label): i for i,(url,label) in enumerate(links)}
        for done, future in enumerate(as_completed(futures), 1):
            i = futures[future]
            try: rows[i] = future.result()
            except Exception as exc:
                errors.append(f"{links[i][0]}: {type(exc).__name__}: {str(exc)[:160]}")
            if progress_callback:
                progress_callback({"stage":"details","progress":15 + int(75*done/len(links)),"completed":done,"total":len(links),"found":len(links)})
            time.sleep(0.03)
    candidates = [x for x in rows if x]
    _LAST_STATUS.update({
        "last_checked_at": datetime.now(timezone.utc).isoformat(),
        "last_result": "success" if candidates and not errors else ("partial" if candidates else "error"),
        "candidates_found": len(candidates), "total_count": len(links),
        "filtered_non_recruitment": max(0, len(links) - len(candidates) - len(errors)),
        "pages_checked": 1, "pages_expected": 1,
        "error": " | ".join(errors[:10]) if errors else None,
    })
    if not candidates:
        raise RuntimeError("Kamu1 haber detaylarından kullanılabilir ilan çıkarılamadı: " + (_LAST_STATUS["error"] or "bilinmeyen hata"))
    if progress_callback:
        progress_callback({"stage":"ready","progress":95,"completed":len(candidates),"total":len(links),"found":len(candidates)})
    return candidates


def source_status():
    return {"key":"KAMU1","name":SOURCE_NAME,"url":BASE_URL,
            "mode":"Kamu1 kamu alımları kategori listesi ve haber detayları; özgün özet için yapılandırılmış alan çıkarımı",
            **_LAST_STATUS}
