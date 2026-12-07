"""MemuRobotu collector. Listings are always queued as pending for admin review."""
import io
import re
import time
from datetime import datetime, timezone
from pypdf import PdfReader
from html.parser import HTMLParser
from urllib.parse import urljoin, urlparse, parse_qs
from urllib.request import Request, build_opener
from ..text_cleaning import clean_listing_text
from concurrent.futures import ThreadPoolExecutor, as_completed

BASE_URL = "https://memurobotu.com/ilanlar/tumu"
HOSTS = {"memurobotu.com", "www.memurobotu.com"}
SOURCE_NAME = "MemuRobotu – Tüm kamu personel ilanları"
MAX_PAGES = 100
MAX_LISTINGS = 3000
_LAST_STATUS = {}
SOURCES = {"MEMUROBOTU": {"name": SOURCE_NAME, "url": BASE_URL,
    "mode": "Tüm kamu personel ilanları; sayfalama tamamlanır"}}
_SESSION = build_opener()


class _HTML(HTMLParser):
    BLOCKS = {"h1", "h2", "h3", "h4", "h5", "h6", "p", "li", "td", "th", "dt", "dd"}
    SKIP_CONTENT = {"script", "style", "noscript", "svg", "iframe", "template"}
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.links, self.blocks = [], []
        self.href, self.link_text, self.tag, self.parts = None, [], None, []
        self.skip_depth = 0
    def handle_starttag(self, tag, attrs):
        tag, attrs = tag.lower(), dict(attrs)
        if self.skip_depth:
            if tag in self.SKIP_CONTENT: self.skip_depth += 1
            return
        if tag in self.SKIP_CONTENT:
            self.skip_depth = 1
            self._block()
            self._link()
            return
        if tag == "a":
            self._link()
            self.href, self.link_text = attrs.get("href"), []
        if tag in self.BLOCKS:
            self._block()
            self.tag, self.parts = tag, []
    def handle_startendtag(self, tag, attrs):
        if tag.lower() not in self.SKIP_CONTENT:
            self.handle_starttag(tag, attrs)
            self.handle_endtag(tag)
    def handle_data(self, data):
        if self.skip_depth:
            return
        if self.href is not None: self.link_text.append(data)
        if self.tag is not None: self.parts.append(data)
    def handle_endtag(self, tag):
        tag = tag.lower()
        if self.skip_depth:
            if tag in self.SKIP_CONTENT: self.skip_depth = max(0, self.skip_depth - 1)
            return
        if tag == "a": self._link()
        if self.tag == tag: self._block()
    def close(self):
        super().close()
        self._link()
        self._block()
    def _link(self):
        if self.href is not None:
            self.links.append((self.href, " ".join(" ".join(self.link_text).split())))
        self.href, self.link_text = None, []
    def _block(self):
        value = " ".join(" ".join(self.parts).split())
        if value: self.blocks.append((self.tag, value))
        self.tag, self.parts = None, []


def checked_at():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def page_url(page=1):
    return BASE_URL if page == 1 else BASE_URL + f"?sayfa={page}"


def _get(url, timeout=18):
    p = urlparse(url)
    if p.scheme != "https" or p.hostname not in HOSTS:
        raise ValueError("Yalnızca MemuRobotu HTTPS adresleri okunabilir")
    req = Request(url, headers={"User-Agent": "KamuPusula/1.0 (+public listing integration)",
        "Accept": "text/html,application/xhtml+xml", "Accept-Language": "tr-TR,tr;q=0.9"})
    with _SESSION.open(req, timeout=timeout) as response:
        final = urlparse(response.geturl())
        if response.status != 200 or final.scheme != "https" or final.hostname not in HOSTS:
            raise RuntimeError(f"MemuRobotu HTTP {response.status}")
        if "html" not in response.headers.get("Content-Type", "").lower():
            raise RuntimeError("Kaynak yanıtı HTML değil")
        return response.read(5_000_000).decode("utf-8", "replace")


def _get_pdf(url, timeout=22):
    """Download a bounded HTTPS PDF and extract its selectable text."""
    parsed = urlparse(str(url or ""))
    if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password:
        raise ValueError("PDF bağlantısı güvenli bir HTTPS adresi olmalı")
    req = Request(url, headers={
        "User-Agent": "KamuPusula/1.0 (+public listing integration)",
        "Accept": "application/pdf,application/octet-stream;q=0.9,*/*;q=0.5",
    })
    with _SESSION.open(req, timeout=timeout) as response:
        final = urlparse(response.geturl())
        if response.status != 200 or final.scheme != "https" or not final.hostname:
            raise RuntimeError("Resmî PDF indirilemedi")
        raw = response.read(12_000_001)
    if len(raw) > 12_000_000 or not raw.startswith(b"%PDF-"):
        raise ValueError("PDF dosyası geçersiz veya izin verilen boyutu aşıyor")
    reader = PdfReader(io.BytesIO(raw), strict=False)
    pages = []
    for page in reader.pages[:30]:
        value = page.extract_text() or ""
        if value.strip():
            pages.append(value)
    return "\n".join(pages)[:80000].strip()


def _pdf_publication_date(pdf_text):
    """Read only an explicitly labelled publication/announcement date from PDF text."""
    if not pdf_text:
        return None
    lines = [re.sub(r"\s+", " ", line).strip() for line in pdf_text.splitlines()]
    label = re.compile(
        r"(?:yay\s*[ıi]n(?:lanma|lanma)?|yay[ıi]mlanma|ilan|duyuru|neşir|nesir)\s*"
        r"(?:tarihi|tarihinde|tarih)\s*[:：-]?",
        re.I,
    )
    for index, line in enumerate(lines):
        match = label.search(line)
        if not match:
            continue
        candidate = _date(line[match.end():])
        if not candidate and index + 1 < len(lines):
            candidate = _date(lines[index + 1])
        if candidate:
            return candidate
    match = re.search(
        r"((?:\d{1,2}[./-]\d{1,2}[./-]20\d{2})|(?:20\d{2}-\d{1,2}-\d{1,2})|(?:\d{1,2}\s+[A-Za-zÇĞİÖŞÜçğıöşü]+\s+20\d{2}))"
        r"\s+(?:tarihinde\s+)?(?:yayımlanmış|yayınlanmış|ilan\s+edilmiş)",
        pdf_text,
        re.I,
    )
    return _date(match.group(1)) if match else None

def _html_publication_date(html, blocks, page_text):
    """Find a publication date on the notice page, never a deadline or application date."""
    # Structured metadata is preferred because it is explicitly typed as publication time.
    metadata_patterns = (
        r'<meta[^>]+(?:property|name)=["\'](?:article:published_time|datePublished|publishdate|publication_date)["\'][^>]+content=["\']([^"\']+)["\']',
        r'<meta[^>]+content=["\']([^"\']+)["\'][^>]+(?:property|name)=["\'](?:article:published_time|datePublished|publishdate|publication_date)["\']',
        r'"datePublished"\s*:\s*"([^"]+)"',
    )
    for pattern in metadata_patterns:
        match = re.search(pattern, html or "", re.I)
        if match:
            parsed = _date(match.group(1))
            if parsed:
                return parsed

    # Date labels are matched as complete labels; generic "Tarih" is intentionally excluded.
    labels = (
        "Yayın tarihi", "Yayınlanma tarihi", "Yayımlanma tarihi",
        "İlan yayın tarihi", "İlan yayımlanma tarihi", "İlan tarihi",
        "Duyuru tarihi", "Yayımlanma tarihi", "Eklenme tarihi",
        "Yayın tarihi:", "Yayın:",
    )
    parsed = _labeled_date(blocks, page_text, labels)
    if parsed:
        return parsed

    # Some pages render the same explicit label inline or in a <time> element.
    patterns = (
        r"(?:yay[ıi]n(?:lanma|lanma)?|yayımlanma|ilan|duyuru|eklenme)\s*tarihi\s*[:：-]?\s*([^|<\n]{4,50})",
        r"\bYayın\s*[:：-]\s*([^|<\n]{4,40})",
        r'<time[^>]*(?:itemprop=["\']datePublished["\']|class=["\'][^"\']*(?:published|publication)[^"\']*["\'])[^>]*datetime=["\']([^"\']+)["\']',
    )
    for pattern in patterns:
        match = re.search(pattern, html or "", re.I)
        if match:
            parsed = _date(match.group(1))
            if parsed:
                return parsed
    return None


def _listing_url(url):
    p = urlparse(url)
    return p.scheme == "https" and p.hostname in HOSTS and bool(re.match(r"^/ilan/[^/]+/?$", p.path))


def _date(text):
    value = str(text or "")
    iso = re.search(r"\b(20\d{2})[-/.](\d{1,2})[-/.](\d{1,2})(?=\b|T)", value)
    if iso:
        year, month, day = map(int, iso.groups())
        try:
            return datetime(year, month, day).date().isoformat()
        except ValueError:
            return None
    numeric = re.search(r"\b(\d{1,2})[./-](\d{1,2})[./-](20\d{2})(?=\b|T)", value)
    if numeric:
        day, month, year = map(int, numeric.groups())
        try:
            return datetime(year, month, day).date().isoformat()
        except ValueError:
            return None
    months = {"ocak":"01","şubat":"02","mart":"03","nisan":"04","mayıs":"05","haziran":"06",
      "temmuz":"07","ağustos":"08","eylül":"09","ekim":"10","kasım":"11","aralık":"12"}
    m = re.search(r"\b(\d{1,2})\s+([a-zçğıöşü]+)\s+(20\d{2})\b", value, re.I)
    if not m or m.group(2).casefold() not in months:
        return None
    try:
        return datetime(int(m.group(3)), int(months[m.group(2).casefold()]), int(m.group(1))).date().isoformat()
    except ValueError:
        return None

def _listing_links(html):
    p = _HTML(); p.feed(html); p.close()
    links, seen = [], set()
    for href, label in p.links:
        if not href: continue
        url = urljoin(BASE_URL, href)
        if _listing_url(url) and url not in seen:
            seen.add(url); links.append((url, label))
    return links, p


def _count(html):
    m = re.search(r"(\d[\d.,]*)\s+açık\s+ilan", html, re.I)
    if not m: m = re.search(r"(\d[\d.,]*)\s+ilan\s+Filtrele", html, re.I)
    return int(re.sub(r"\D", "", m.group(1))) if m else None


def _pages(parser):
    nums = [1]
    for href, _ in parser.links:
        if not href: continue
        p = urlparse(urljoin(BASE_URL, href))
        if p.hostname not in HOSTS: continue
        for k in ("sayfa", "page"):
            nums += [int(x) for x in parse_qs(p.query).get(k, []) if x.isdigit()]
    return min(max(nums), MAX_PAGES)


def _labeled_value(blocks, text, labels):
    label_pattern = "|".join(re.escape(x) for x in labels)
    for index, (_, block) in enumerate(blocks):
        match = re.match(rf"^\s*(?:{label_pattern})\s*[:：-]?\s*(.*)$", block, re.I)
        if match and match.group(1).strip():
            return match.group(1).strip()
        if re.fullmatch(rf"\s*(?:{label_pattern})\s*[:：-]?\s*", block, re.I) and index + 1 < len(blocks):
            return blocks[index + 1][1].strip()
    match = re.search(rf"(?:{label_pattern})\s*[:：-]\s*([^|\n]+)", text, re.I)
    return match.group(1).strip() if match else None


def _labeled_date(blocks, text, labels):
    value = _labeled_value(blocks, text, labels)
    return _date(value) if value else None


def _extract_positions(blocks):
    labels = ("Kadrolar", "Kadro", "Kadro bilgileri", "Kadro dağılımı", "Alınacak kadrolar", "Pozisyonlar", "Unvanlar", "Alım yapılacak kadrolar")
    label_pattern = "|".join(re.escape(label) for label in sorted(labels, key=len, reverse=True))
    values, collecting = [], False
    for _, block in blocks:
        clean = block.strip()
        if re.match(rf"^(?:{label_pattern})\s*[:：-]?", clean, re.I):
            collecting = True
            tail = re.sub(rf"^(?:{label_pattern})\s*[:：-]?\s*", "", clean, flags=re.I).strip()
            if tail: values.append(tail)
            continue
        if collecting:
            if re.match(r"^(?:ilan|başvuru|son başvuru|kontenjan|öğrenim|şartlar|açıklama)", clean, re.I):
                break
            if clean: values.append(clean)
    return list(dict.fromkeys(v[:500] for v in values if v))[:100]


def _plain_fragment(fragment):
    parser = _HTML()
    parser.feed("<p>" + fragment + "</p>")
    parser.close()
    return " ".join(value for _, value in parser.blocks).strip()


def _extract_position_details(html):
    details = []
    for row in re.findall(r"<tr\b[^>]*>(.*?)</tr>", html, re.I | re.S):
        title_match = re.search(r"<th\b[^>]*scope=['\"]row['\"][^>]*>(.*?)(?:<details\b|</th>)", row, re.I | re.S)
        if not title_match:
            continue
        title = _plain_fragment(title_match.group(1))
        cells = {}
        for label, value in re.findall(r"<td\b[^>]*data-label=['\"]([^'\"]+)['\"][^>]*>(.*?)</td>", row, re.I | re.S):
            cells[label.strip().casefold()] = _plain_fragment(value)
        parser = _HTML()
        parser.feed(row)
        parser.close()
        fields = parser.blocks
        extra = {}
        for index, (tag, value) in enumerate(fields):
            if tag == "dt" and index + 1 < len(fields) and fields[index + 1][0] == "dd":
                key = value.strip().casefold()
                if key in ("görev tanımı", "tercih sebepleri", "diğer şartlar"):
                    extra[key] = fields[index + 1][1]
        item = {
            "title": title[:180],
            "vacancy": cells.get("kontenjan", ""),
            "education": cells.get("eğitim", ""),
            "exam_type": cells.get("sınav türü", ""),
            "duty": extra.get("görev tanımı", "")[:1800],
            "preferences": extra.get("tercih sebepleri", "")[:1800],
            "other_conditions": extra.get("diğer şartlar", "")[:1800],
        }
        if item["title"]:
            details.append(item)
    return details[:50]

def _card_metadata(card_label):
    """Extract the compact fields visible on MemuRobotu's listing cards."""
    label = re.sub(r"\s+", " ", card_label or "").strip()
    if not label:
        return {}
    result = {}
    categories = ("Sözleşmeli personel", "Akademik personel", "Askeri personel", "İşçi", "Memur")
    category = next((x for x in categories if re.search(rf"\b{re.escape(x)}\b", label, re.I)), None)
    if category:
        result["recruitment_type"] = category
    rules = {}
    scores = sorted(set(x.upper() for x in re.findall(r"\bKPSS\s*(P\d{1,3})\b", label, re.I)))
    if scores:
        rules["kpss_score_types"] = scores
    if rules:
        result["eligibility_rules"] = rules

    cities = ("Adana","Afyonkarahisar","Ağrı","Aksaray","Amasya","Ankara","Antalya","Ardahan","Artvin","Aydın",
        "Balıkesir","Bartın","Batman","Bayburt","Bilecik","Bingöl","Bitlis","Bolu","Burdur","Bursa","Çanakkale",
        "Çankırı","Çorum","Denizli","Diyarbakır","Edirne","Elazığ","Erzincan","Erzurum","Eskişehir","Gaziantep",
        "Giresun","Gümüşhane","Hakkâri","Hatay","Iğdır","Isparta","İstanbul","İzmir","Kahramanmaraş","Karabük",
        "Karaman","Kars","Kastamonu","Kayseri","Kırıkkale","Kırklareli","Kırşehir","Kilis","Kocaeli","Konya",
        "Kütahya","Malatya","Manisa","Mardin","Mersin","Muğla","Muş","Nevşehir","Niğde","Ordu","Osmaniye",
        "Rize","Sakarya","Samsun","Siirt","Sinop","Sivas","Şanlıurfa","Şırnak","Tekirdağ","Tokat","Trabzon",
        "Tunceli","Uşak","Van","Yalova","Yozgat","Zonguldak")
    city_match = re.search(r"\b(" + "|".join(map(re.escape, cities)) + r")\s+Son gün\b", label, re.I)
    if city_match:
        result["city"] = city_match.group(1)

    return result


def _extract_kpss_facts(text):
    """Extract every explicitly listed KPSS score type and any explicit minimum score."""
    source = re.sub(r"\s+,", ",", str(text or ""))
    score_types = set()

    # A KPSS label often governs a comma-separated list, e.g.:
    # "KPSS P12, P14, P24, P29 ve P34". Capture the whole adjacent list.
    list_pattern = re.compile(
        r"\bKPSS\b(?:\s+puan\s+tür(?:ü|leri))?\s*[:：-]?\s*"
        r"P\s*\d{1,3}(?:(?:\s*[,;/&]\s*|\s+ve\s+)(?:KPSS\s*)?P\s*\d{1,3})*",
        re.I,
    )
    for match in list_pattern.finditer(source):
        score_types.update(
            f"P{value}" for value in re.findall(r"\bP\s*(\d{1,3})\b", match.group(0), re.I)
        )

    # Also accept repeated explicit forms such as "KPSS P12 ... KPSS P14".
    score_types.update(
        f"P{value}" for value in re.findall(r"\bKPSS\s*P\s*(\d{1,3})\b", source, re.I)
    )
    score_order = {f"P{i}": i for i in range(1, 1000)}
    ordered_scores = sorted(score_types, key=lambda value: score_order.get(value, 1000))

    minimum = None
    minimum_patterns = (
        r"\bKPSS\s*P\s*\d{1,3}\s*(?:puan(?:ı|i|u|ü)?(?:\s+türünden)?|puan\s+türünden)?\s*(?:en az|en düşük|minimum)\s*[:：-]?\s*(\d{2,3})(?:[.,]\d+)?\s*(?:puan)?\b",
        r"\bKPSS\s*(?:puan(?:ı|i|u|ü)?|puan\s+türü)\s*(?:en az|en düşük|minimum)\s*[:：-]?\s*(\d{2,3})(?:[.,]\d+)?\s*(?:puan)?\b",
        r"\bKPSS(?:['’]den|den)?\s*(?:en az|en düşük|minimum)\s*[:：-]?\s*(\d{2,3})(?:[.,]\d+)?\s*puan\b",
        r"\b(?:en az|en düşük|minimum)\s*(\d{2,3})(?:[.,]\d+)?\s*puan\s+(?:almak|almış olmak|KPSS)",
    )
    for pattern in minimum_patterns:
        match = re.search(pattern, source, re.I)
        if match:
            value = int(match.group(1))
            if 0 <= value <= 100:
                minimum = value
                break
    if minimum is None:
        match = re.search(r"KPSS.{0,180}?(?:en az|en düşük|minimum)\s*[:：-]?\s*(\d{2,3})(?:[.,]\d+)?\s*(?:puan)?", source, re.I)
        if match and 0 <= int(match.group(1)) <= 100:
            minimum = int(match.group(1))

    facts = {"kpss_score_types": ordered_scores, "kpss_min_score": minimum}
    # Keep oral examination as a separate, explicit exam-type fact for the public card.
    if re.search(r"\bsözlü\s+sınav(?:ı)?\b", source, re.I):
        facts["exam_type"] = "Sözlü sınav"
    elif re.search(r"\byazılı\s+ve\s+sözlü\s+sınav(?:ı)?\b", source, re.I):
        facts["exam_type"] = "Yazılı ve sözlü sınav"
    return facts

def _extract_language_facts(text):
    """Extract explicit YDS/e-YDS requirements from the official notice or PDF."""
    source = re.sub(r"\s+", " ", str(text or ""))
    facts = {}
    score = re.search(
        r"(?:YDS|e\s*-\s*YDS).{0,100}?(?:en az|en düşük|minimum)\s*[:：-]?\s*(\d{2,3})(?:[.,]\d+)?",
        source, re.I,
    )
    if not score:
        score = re.search(
            r"(?:en az|en düşük|minimum)\s*[:：-]?\s*(\d{2,3})(?:[.,]\d+)?\s*(?:puan\s*)?(?:YDS|e\s*-\s*YDS)",
            source, re.I,
        )
    if score and 0 <= int(score.group(1)) <= 100:
        facts["yds_min_score"] = int(score.group(1))
    level = re.search(
        r"(?:YDS|e\s*-\s*YDS).{0,100}?\b([A-E])\s*(?:düzey|seviy)",
        source, re.I,
    )
    if not level:
        level = re.search(
            r"\b([A-E])\s*(?:düzey|seviy).{0,80}?(?:YDS|e\s*-\s*YDS)",
            source, re.I,
        )
    if level:
        facts["yds_level"] = level.group(1).upper()
    if re.search(r"(?:YDS|e\s*-\s*YDS).{0,100}İngilizce|İngilizce.{0,100}(?:YDS|e\s*-\s*YDS)", source, re.I):
        facts["yds_language"] = "İngilizce"
    if re.search(r"\be\s*-\s*YDS\b", source, re.I):
        facts["yds_exam_types"] = ["YDS", "e-YDS"]
    elif re.search(r"\bYDS\b", source, re.I):
        facts["yds_exam_types"] = ["YDS"]
    return facts


def _extract_departments(text):
    """Extract explicit department lists without guessing from institution names."""
    source = re.sub(r"\s+", " ", str(text or ""))
    pattern = re.compile(
        r"((?:[A-ZÇĞİÖŞÜ][^.;:\n]{2,260}?)(?:bölümlerinden|bölümünden|programlarından|programından|alanlarından|alanından))\s*(?:mezun|lisans|diploma|öğrenim)",
        re.I,
    )
    for match in pattern.finditer(source):
        segment = match.group(1)
        segment = re.sub(r"^(?:ilgili|aşağıdaki|belirtilen|şu)\s+", "", segment, flags=re.I)
        segment = re.sub(r"(?:bölümlerinden|bölümünden|programlarından|programından|alanlarından|alanından)$", "", segment, flags=re.I)
        # Split only explicit list separators; keep compound departments such as
        # "Siyaset Bilimi ve Kamu Yönetimi" intact.
        values = [re.sub(r"\s+", " ", value).strip(" ,:-") for value in re.split(r"\s*[,;]\s*", segment)]
        values = [value for value in values if 2 <= len(value) <= 100]
        if values:
            return list(dict.fromkeys(values))[:30]
    return []


def _is_official_host(host):
    host = (host or "").lower().rstrip(".")
    return any(host == suffix or host.endswith("." + suffix)
               for suffix in ("gov.tr", "edu.tr", "bel.tr", "k12.tr"))


def _find_official_pdf(official_url, timeout=12):
    """Find a PDF linked from the already-selected official institution notice page."""
    parsed = urlparse(str(official_url or ""))
    if parsed.scheme != "https" or not _is_official_host(parsed.hostname):
        return None
    if parsed.path.casefold().endswith(".pdf"):
        return official_url
    request = Request(official_url, headers={
        "User-Agent": "KamuPusula/1.0 (+public listing integration)",
        "Accept": "text/html,application/xhtml+xml",
        "Accept-Language": "tr-TR,tr;q=0.9",
    })
    try:
        with _SESSION.open(request, timeout=timeout) as response:
            final = urlparse(response.geturl())
            content_type = response.headers.get("Content-Type", "").lower()
            if (response.status != 200 or final.scheme != "https"
                    or not _is_official_host(final.hostname)
                    or "html" not in content_type):
                return None
            html = response.read(3_000_000).decode("utf-8", "replace")
        parser = _HTML()
        parser.feed(html)
        parser.close()
        for href, label in parser.links:
            if not href:
                continue
            target = urljoin(official_url, href)
            candidate = urlparse(target)
            if (candidate.scheme == "https" and _is_official_host(candidate.hostname)
                    and (candidate.path.casefold().endswith(".pdf")
                         or "pdf" in label.casefold())):
                return target
    except Exception:
        return None
    return None


def _get_official_notice_text(official_url, timeout=12):
    """Extract readable notice text from the selected official institution HTML page."""
    parsed = urlparse(str(official_url or ""))
    if parsed.scheme != "https" or not _is_official_host(parsed.hostname):
        return "", []
    request = Request(official_url, headers={
        "User-Agent": "KamuPusula/1.0 (+public listing integration)",
        "Accept": "text/html,application/xhtml+xml",
        "Accept-Language": "tr-TR,tr;q=0.9",
    })
    try:
        with _SESSION.open(request, timeout=timeout) as response:
            final = urlparse(response.geturl())
            content_type = response.headers.get("Content-Type", "").lower()
            if (response.status != 200 or final.scheme != "https"
                    or not _is_official_host(final.hostname)
                    or "html" not in content_type):
                return "", []
            html = response.read(3_000_000).decode("utf-8", "replace")
        parser = _HTML()
        parser.feed(html)
        parser.close()
        ignored = {
            "ana sayfa", "anasayfa", "menü", "menu", "arama", "giriş", "giriş yap",
            "üye ol", "iletişim", "iletişim bilgileri", "duyurular", "yazdır",
            "paylaş", "paylas", "facebook", "twitter", "instagram", "linkedin",
            "çerez politikası", "kişisel verilerin korunması", "site haritası",
        }
        blocks, seen = [], set()
        for tag, value in parser.blocks:
            clean = re.sub(r"\s+", " ", value).strip()
            key = clean.casefold()
            if len(clean) < 8 or key in ignored or key in seen:
                continue
            if re.match(r"^(?:ana sayfa|menü|arama|giriş yap|üye ol|paylaş|yazdır)\b", clean, re.I):
                continue
            seen.add(key)
            blocks.append((tag, clean))
        text = "\n\n".join(value for _, value in blocks)[:12000].strip()
        return (text if len(text) >= 120 else ""), blocks
    except Exception:
        return "", []


def _detail(url, card_label=""):
    html = _get(url)
    p = _HTML(); p.feed(html); p.close()
    card = _card_metadata(card_label)
    blocks = [v for _, v in p.blocks]
    text = " ".join(blocks)
    h1 = next((v for tag, v in p.blocks if tag == "h1"), None)
    title = (h1 or card_label or "Kamu personel alım ilanı").strip()
    # The aggregator may append structured card metadata (department/KPSS) to its heading.
    # Keep the actual role title separate from those fields.
    title = re.split(r"\s+(?=Bölüm\s*[:：])", title, maxsplit=1, flags=re.I)[0].strip()
    title = re.split(r"\s+(?=KPSS\s*(?:P\s*\d+)?(?:\s|$))", title, maxsplit=1, flags=re.I)[0].strip()
    title = re.sub(r"\s+", " ", title).strip(" -–—:;,.")
    institution = "Kurum bilgisi ilan detayında doğrulanacak"
    for href, label in p.links:
        path = urlparse(urljoin(url, href or "")).path
        if ("/kurum/" in path or "/kurumlar/" in path) and label:
            institution = label.strip(" ›»")[:180]; break
    if institution.startswith("Kurum bilgisi"):
        for value in blocks:
            if re.search(r"(Üniversitesi|Belediye Başkanlığı|Genel Müdürlüğü|Bakanlığı|Ajansı)$", value, re.I) and len(value) < 180:
                institution = value; break

    # Capture the explicitly labelled official notice URL from the aggregator page.
    # Only retain HTTPS links on recognized public-sector domains; do not follow arbitrary links.
    official = None
    for href, label in p.links:
        if not href:
            continue
        candidate = urlparse(urljoin(url, href))
        label_text = " ".join((label or "").split()).casefold()
        if (candidate.scheme == "https" and _is_official_host(candidate.hostname)
                and ("resmî ilan" in label_text or "resmi ilan" in label_text
                     or "resmî duyuru" in label_text or "resmi duyuru" in label_text)):
            official = candidate.geturl()
            break
    application_portal = None
    pdf_url = None
    pdf_text = ""
    official_text, official_blocks = ("", [])
    html_text = text
    html_blocks = p.blocks
    notice_blocks = html_blocks
    text = html_text
    # Read publication date only from the MemuRobotu detail page.
    announcement_start = _html_publication_date(html, html_blocks, html_text)
    application_start = _labeled_date(notice_blocks, text, ("Başvuru başlangıç tarihi", "Başvuru başlangıcı", "Başvuruların başlangıç tarihi", "Başvuruların başlangıcı", "Başlangıç tarihi"))
    application_end = _labeled_date(notice_blocks, text, ("Başvuru bitiş tarihi", "Başvuru bitiş", "İlan bitiş tarihi", "İlan bitiş", "Son başvuru tarihi", "Son başvuru"))
    deadline = application_end or card.get("deadline")
    if not deadline:
        m = re.search(r"Son başvuru\s*(?:tarihi)?\s*(\d{1,2}\s+[A-Za-zÇĞİÖŞÜçğıöşü]+\s+20\d{2})", text, re.I)
        if m: deadline = _date(m.group(1))
    m = re.search(r"Kontenjan\s*[:：-]?\s*(\d[\d.]*)\s*(?:kişi|adet)?", text, re.I)
    count = int(m.group(1).replace(".", "")) if m else card.get("vacancy_count")
    positions = _extract_positions(notice_blocks)

    category_text = text.casefold()
    # Explicit contract status takes precedence over generic mentions of "memur".
    if re.search(r"\b(sözleşmeli\s+personel|4\s*/\s*b|4-b)\b", category_text, re.I):
        category = "Sözleşmeli personel"
    else:
        category = next((x for x in ("Akademik personel","Askeri personel","İşçi","Memur")
            if x.casefold() in category_text), None)
    # Merge fields visible on the source listing card; detail-page values take priority.
    category = category or card.get("recruitment_type")
    rules = dict(card.get("eligibility_rules") or {})
    position_details = _extract_position_details(html)
    multi_position_notice = len(positions) > 1 or bool(position_details)
    if multi_position_notice:
        for key in ("education_levels", "gender", "minimum_age", "maximum_age",
                    "age_limit", "age_requirement", "driving_license",
                    "department_requirement", "position_grade", "kpss_score_types",
                    "kpss_year", "minimum_kpss_score", "score_requirement"):
            card_rules = dict(card.get("eligibility_rules") or {})
            card_rules.pop(key, None)
            rules = card_rules
    # Do not infer a notice-wide education level from a title or arbitrary mention.
    education = []
    for label, pattern in (
        ("Ortaöğretim", r"(?:ortaöğretim|lise) mezunu olmak"),
        ("Ön lisans", r"ön\s*lisans mezunu olmak|önlisans mezunu olmak"),
        ("Lisans", r"lisans mezunu olmak"),
        ("Yüksek lisans", r"yüksek lisans mezunu olmak|yüksek lisans derecesine sahip olmak"),
        ("Doktora", r"doktora mezunu olmak|doktora derecesine sahip olmak"),
    ):
        if not multi_position_notice and re.search(pattern, text, re.I):
            education.append(label)
    if education:
        rules["education_levels"] = list(dict.fromkeys(education))
    if position_details:
        rules["position_details"] = position_details
        rules.pop("education_levels", None)
        # Gender/age may belong to a single row; do not publish as a global rule.
        rules.pop("gender", None)
        rules.pop("minimum_age", None)
        rules.pop("maximum_age", None)
    # Copy the same summary-card values shown on the source listing page.
    for key, labels in (
        ("score_requirement", ("Puan şartı", "KPSS puan şartı")),
        ("exam_type", ("Sınav türü", "Sınav şekli")),
        ("application_place", ("Başvuru yeri", "Başvuru adresi")),
    ):
        value = _labeled_value(notice_blocks, text, labels)
        if value: rules[key] = value[:500]
    # Common KPSS facts are retained for multi-position notices when the notice
    # states them globally. A weighted percentage is not an eligibility threshold.
    kpss_facts = _extract_kpss_facts(text)
    if kpss_facts["kpss_score_types"]:
        rules["kpss_score_types"] = kpss_facts["kpss_score_types"]
    if kpss_facts["kpss_min_score"] is not None:
        rules["kpss_min_score"] = kpss_facts["kpss_min_score"]
    if kpss_facts.get("exam_type"):
        rules["exam_type"] = kpss_facts["exam_type"]
    language_facts = _extract_language_facts(text)
    rules.update(language_facts)
    departments = _extract_departments(text)
    if departments:
        rules["departments"] = departments
    year_match = re.search(r"KPSS.{0,100}?(20\d{2})\s*yılı", text, re.I)
    if year_match:
        rules["kpss_year"] = int(year_match.group(1))
    # Province comes from explicit location syntax, not every city name mentioned in the notice.
    city_match = re.search(r"\b([A-ZÇĞİÖŞÜ][a-zçğıöşü]+)\s+ili\s+[A-ZÇĞİÖŞÜ]", text)
    if not city_match:
        city_match = re.search(r"\b(Samsun|Ankara|İstanbul|İzmir|Bursa|Antalya|Konya|Kayseri|Trabzon|Adana|Eskişehir|Gaziantep|Mersin|Ordu|Tokat|Yozgat|Sivas|Van|Rize|Muğla|Manisa|Denizli|Erzurum|Malatya|Mardin|Tekirdağ|Yalova|Zonguldak|Çanakkale|Bilecik|Ardahan|Şanlıurfa|Diyarbakır)\s*(?:—|/|-)", text, re.I)
    city = city_match.group(1) if city_match else card.get("city")
    # Some source versions flatten the position table into one text row.
    if not position_details:
        row_match = re.search(r"\b(Mimar|Mühendis|Avukat|Memur|Tekniker|Teknisyen|Şoför|Zabıta|İtfaiye eri)\b.{0,240}?(\d+)\s*(?:kişi)?\s*.{0,120}?(Lisans|Ön lisans|Önlisans|Lise|Ortaöğretim)", text, re.I)
        if row_match:
            position_details = [{"title":row_match.group(1),"vacancy":row_match.group(2),
                "education":row_match.group(3),"exam_type":None,"duty":"","preferences":"","other_conditions":""}]
    if position_details:
        rules["position_details"] = position_details
        rules.pop("education_levels", None)
        rules.pop("gender", None)
        rules.pop("minimum_age", None)
        rules.pop("maximum_age", None)
        # Store concise position names separately; keep full requirements in eligibility_rules.
        positions = list(dict.fromkeys(x["title"] for x in position_details if x.get("title")))
        first_position = position_details[0]
        if first_position.get("vacancy") and not count:
            count_match = re.search(r"\d+", first_position["vacancy"])
            if count_match: count = int(count_match.group())
        # Keep each position's education requirement inside position_details.
        # Do not promote the first row's requirement to every position in the notice.
    department = re.search(r"((?:mimarlık|mühendislik|hukuk|iktisat|işletme|bilgisayar|elektrik|makine|inşaat|hemşirelik|öğretmenlik)[^.]{0,140}?(?:programından|bölümünden|alanından)[^.]{0,40}?mezun olmak)", text, re.I) if not multi_position_notice and not position_details else None
    if department:
        rules["department_requirement"] = department.group(0).strip()[:300]
    grade = re.search(r"\b(?:kadro\s+derecesi|derecesi)\s*[:：-]?\s*(\d{1,2})\b", text, re.I) if not multi_position_notice and not position_details else None
    if not grade and not multi_position_notice and not position_details:
        grade = re.search(r"\b(?:TH|GİH|GİH|SH|AH)\s+(\d{1,2})\s+\d+\s+P\d", text, re.I)
    if grade: rules["position_grade"] = int(grade.group(1))
    license_match = re.search(r"\b([A-Z])\s*sınıfı\s+sürücü\s+belges", text, re.I) if not multi_position_notice and not position_details else None
    if license_match: rules["driving_license"] = license_match.group(1).upper()
    gender_match = re.search(r"(?:cinsiyet|cinsiyet şartı)\s*[:：-]?\s*(Kadın\s*/\s*Erkek|Kadın|Erkek)", text, re.I) if not multi_position_notice and not position_details else None
    if gender_match: rules["gender"] = re.sub(r"\s+", " ", gender_match.group(1))
    district_match = re.search(r"\b(?:ili|ilçesi)\s+([A-ZÇĞİÖŞÜ][a-zçğıöşü]+)\s+(?:Belediye|Kaymakamlık)", text)
    if district_match: rules["district"] = district_match.group(1)
    age_range = re.search(r"(?:yaş şartı|yaş koşulu)\s*[:：-]?\s*(\d{1,2})\s*[-–]\s*(\d{1,2})\s*yaş", text, re.I) if not multi_position_notice and not position_details else None
    if age_range:
        rules["minimum_age"] = int(age_range.group(1))
        rules["maximum_age"] = int(age_range.group(2))
    if institution.startswith("Kurum bilgisi"):
        institution_match = re.search(r"([A-ZÇĞİÖŞÜ][^|.]{2,100}(?:Belediye Başkanlığı|Belediyesi|Üniversitesi|Genel Müdürlüğü|Bakanlığı))", text)
        if institution_match: institution = institution_match.group(1).strip()[:180]
    # Preserve the MemuRobotu detail-page content as the imported listing description.
    # Structured facts belong in their API fields, not duplicated in the notice body.
    desc = []
    # Prefer the source page's dedicated "İlan metni" section when present.
    # Keep the whole detail page as a compatibility fallback for older layouts.
    notice_text_blocks = []
    in_notice_text = False
    for tag, value in p.blocks:
        heading = re.sub(r"\s+", " ", value or "").strip().casefold()
        if tag in ("h1", "h2", "h3", "h4") and heading == "ilan metni":
            in_notice_text = True
            continue
        if in_notice_text and tag in ("h1", "h2", "h3", "h4"):
            break
        if in_notice_text and value.strip():
            notice_text_blocks.append(value.strip())
    source_notice_blocks = notice_text_blocks or blocks

    seen_blocks = set()
    ignored = {
        "ana sayfa", "ilanlar", "ilan ara", "giriş yap", "üye ol", "devamını oku",
        "paylaş", "yazdır", "favorilere ekle", "karşılaştır", "ilanı paylaş",
        "başvur", "başvuru yap", "ilanı incele", "ilan detayları", "pdf indir",
        "önceki ilan", "sonraki ilan", "filtrele", "tüm ilanlar",
        "puan şartı", "puan şartı yok", "ilan belgeleri",
        "resmî ilan sayfası", "resmi ilan sayfasi", "pdf",
        "açık kadrolar", "acik kadrolar", "ilan geneli",
        "kadro ayrıntıları", "kadro ayrintilari", "ilan başlığı",
        "pozisyon", "eğitim", "yer",
    }
    for value in source_notice_blocks:
        clean = re.sub(r"\s+", " ", value).strip()
        clean = re.sub(r"^(?:Sözleşmeli personel|Memur|İşçi|Akademik personel)\s+\d+\s+gün\s+kaldı\s*", "", clean, flags=re.I)
        if re.match(r"^Kaynak\s*:", clean, re.I):
            continue
        key = clean.casefold()
        if len(clean) < 3 or key == title.casefold() or key in ignored or key in seen_blocks:
            continue
        if re.search(r"^(?:paylaş|yazdır|favori|karşılaştır|başvur|filtrele|giriş yap|üye ol)\b", clean, re.I):
            continue
        seen_blocks.add(key)
        desc.append(clean)
        # A long official notice can contain hundreds of separate list items.
        # Do not stop after the first 100 blocks: that silently truncates conditions.
        if len(desc) >= 600:
            break
    # Keep a generous bounded payload while preserving the end of the notice.
    description = clean_listing_text("\n\n".join(desc)[:40000])
    # Contradictory chronology is not repaired by guessing a likely month.
    invalid_announcement_start = bool(announcement_start and application_end and announcement_start > application_end)
    if invalid_announcement_start:
        announcement_start = None
    if application_start and application_end and application_start > application_end:
        application_start = None
    # Keep provenance explicit: a PDF mirrored by the aggregator is not itself an official-hosted document.
    checked = checked_at()
    source_url = url
    source_name = "MemuRobotu"
    return {"title":title[:240], "institution":institution, "description":description,
      "source_url":source_url, "source_reference_url":url, "source_name":source_name, "official_url":official, "pdf_url":pdf_url,
      "summary_source": None, "eligibility_rules":rules,
      "city":city, "deadline":deadline,
      "announcement_start_date":announcement_start, "application_start_date":application_start,
      "application_end_date":application_end, "positions":positions,
      "recruitment_type":category, "vacancy_count":count, "application_method":application_portal,
      "last_checked_at":checked, "_invalid_announcement_start_date":invalid_announcement_start}


def fetch_memurobotu_announcements(progress_callback=None):
    found, seen, errors = [], set(), []

    def report(stage, percent, completed=0, total=0, found_count=None):
        if progress_callback is None:
            return
        payload = {"stage": stage, "progress": int(max(0, min(100, percent))),
                   "completed": int(completed), "total": int(total)}
        if found_count is not None:
            payload["found"] = int(found_count)
        try:
            progress_callback(payload)
        except Exception:
            # Progress reporting must never interrupt collection.
            pass
    expected, max_page, pages_checked = None, 1, 0
    for page in range(1, MAX_PAGES + 1):
        if page > max_page or len(found) >= MAX_LISTINGS: break
        try:
            html = _get(page_url(page))
            links, parser = _listing_links(html)
            pages_checked += 1
            if expected is None:
                expected, max_page = _count(html), _pages(parser)
            report("listing", 5 + 15 * page / max_page, page, max_page, len(found))
            for url, label in links:
                if url not in seen:
                    seen.add(url); found.append((url, label))
            report("listing", 5 + 15 * page / max_page, page, max_page, len(found))
            if not links: break
            time.sleep(0.12)
        except Exception as exc:
            errors.append(f"Sayfa {page}: {type(exc).__name__}: {exc}")
            break

    rows = [None] * len(found)
    report("details", 20, 0, len(found), len(found))
    with ThreadPoolExecutor(max_workers=6) as pool:
        tasks = {pool.submit(_detail, url, label): i for i,(url,label) in enumerate(found)}
        completed_details = 0
        for task in as_completed(tasks):
            i = tasks[task]; url, label = found[i]
            try: rows[i] = task.result()
            except Exception as exc:
                errors.append(f"Detay {url}: {type(exc).__name__}: {str(exc)[:220]}")
                rows[i] = {"title":(label or "Kamu personel alım ilanı")[:240],
                  "institution":"Kurum bilgisi ilan detayında doğrulanacak",
                  "description":"MemuRobotu listesinde bulundu; ilan detay sayfası geçici olarak okunamadı.",
                   "source_url":url,"source_reference_url":url,"source_name":"MemuRobotu","pdf_url":None,"eligibility_rules":{},
                  "city":None,"deadline":None,"recruitment_type":None,"vacancy_count":None,"application_method":None,
                  "announcement_start_date":None,"application_start_date":None,"application_end_date":None,"positions":[],
                  "last_checked_at":checked_at()}
            completed_details += 1
            report("details", 20 + 60 * completed_details / max(1, len(found)),
                   completed_details, len(found), len(found))

    candidates = [x for x in rows if x]
    complete = bool(candidates) and expected is not None and expected <= MAX_LISTINGS and len(candidates) >= expected and pages_checked == max_page and not errors
    _LAST_STATUS["MEMUROBOTU"] = {"last_checked_at":checked_at(),
      "last_result":"success" if complete else ("partial" if candidates else "error"),
      "progress":85,"stage":"ready",
      "candidates_found":len(candidates),"total_count":expected,"pages_checked":pages_checked,
      "pages_expected":max_page,"error":None if complete else (
        " | ".join(errors) if errors else f"Kaynak toplamı {expected}; alınan {len(candidates)}; sayfa {pages_checked}/{max_page}."),
      "sort":"source_default"}
    report("ready", 85, len(candidates), len(candidates), len(candidates))
    if not candidates: raise RuntimeError(_LAST_STATUS["MEMUROBOTU"]["error"] or "MemuRobotu ilan döndürmedi")
    return candidates


def source_status():
    item = SOURCES["MEMUROBOTU"]; last = _LAST_STATUS.get("MEMUROBOTU", {})
    return [{"key":"MEMUROBOTU","name":item["name"],"url":item["url"],"mode":item["mode"],
      "last_checked_at":last.get("last_checked_at"),"last_result":last.get("last_result","not_checked"),
      "candidates_found":last.get("candidates_found",0),"total_count":last.get("total_count"),
      "pages_checked":last.get("pages_checked",0),"pages_expected":last.get("pages_expected"),
      "error":last.get("error"),"sort":last.get("sort","source_default")}]


# Keep legacy imports working while all routes now use MemuRobotu.
def fetch_ilan_gov_announcements():
    return fetch_memurobotu_announcements()


def fetch_all_announcements():
    return fetch_memurobotu_announcements()
