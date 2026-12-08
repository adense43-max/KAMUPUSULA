"""MemurAlım collector. Structured fields are read from listing cards and detail sections."""
import io
import html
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
SOURCES = {"MEMURALIM": {"name": SOURCE_NAME, "url": BASE_URL,
    "mode": "İlan listesi ve her ilanın detay sayfası; yapılandırılmış başlık, kart ve kadro bilgileri"}}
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



class _ArticleContent(HTMLParser):
    """Capture safe semantic HTML from the source page's .article-content container."""
    ALLOWED = {"p", "br", "div", "section", "article", "h1", "h2", "h3", "h4", "h5", "h6",
               "ul", "ol", "li", "strong", "b", "em", "i", "u", "blockquote", "table",
               "thead", "tbody", "tfoot", "tr", "th", "td", "a", "hr", "sup", "sub"}
    VOID = {"br", "hr"}
    SKIP_TAGS = {"script", "style", "noscript", "svg", "iframe", "template", "form", "button"}
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.depth = 0
        self.skip_depth = 0
        self.parts = []
        self.open_tags = []
    def handle_starttag(self, tag, attrs):
        tag = tag.lower()
        attrs = dict(attrs)
        if self.depth:
            if self.skip_depth:
                if tag in self.SKIP_TAGS: self.skip_depth += 1
                return
            if tag in self.SKIP_TAGS:
                self.skip_depth = 1
                return
            if tag not in self.ALLOWED: return
            if tag == "div":
                self.depth += 1
            if tag == "a":
                href = (attrs.get("href") or "").strip()
                if href.startswith("https://") or href.startswith("http://") or href.startswith("/") or href.startswith("#"):
                    self.parts.append('<a href="' + html.escape(href, quote=True) + '" rel="nofollow noopener noreferrer">')
                    self.open_tags.append("a")
                    return
            if tag in self.VOID:
                self.parts.append("<" + tag + ">")
            else:
                self.parts.append("<" + tag + ">")
                self.open_tags.append(tag)
            return
        if tag == "div" and "article-content" in (attrs.get("class") or "").split():
            self.depth = 1
    def handle_endtag(self, tag):
        tag = tag.lower()
        if not self.depth: return
        if self.skip_depth:
            if tag in self.SKIP_TAGS: self.skip_depth = max(0, self.skip_depth - 1)
            return
        if tag == "div": self.depth -= 1
        if tag in self.ALLOWED and tag not in self.VOID:
            if tag in self.open_tags:
                while self.open_tags:
                    opened = self.open_tags.pop()
                    self.parts.append("</" + opened + ">")
                    if opened == tag: break
    def handle_data(self, data):
        if self.depth and not self.skip_depth:
            self.parts.append(html.escape(data, quote=False))
    def html(self):
        while self.open_tags:
            self.parts.append("</" + self.open_tags.pop() + ">")
        return "".join(self.parts).strip()[:40000]

def checked_at():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def page_url(page=1):
    return BASE_URL if page == 1 else BASE_URL + f"?page={page}"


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
    return (p.scheme == "https" and p.hostname in HOSTS
            and bool(re.match(r"^/ilan/[^/]+/?$", p.path, re.I)))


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

def _is_recruitment_listing(label):
    title = re.sub(r"\s+", " ", str(label or "")).strip()
    if len(title) < 12 or title.casefold() in {"ilan detayı", "ilan detay", "devamını oku"}:
        return False
    if re.search(r"sonuçları|sonuçları açıklandı|sınav takvimi|tercih kılavuzu|rehber|başvuru sonuçları|yerleştirme sonuçları", title, re.I):
        return False
    return bool(re.search(
        r"alım|alacak|alınacak|istihdam edilecek|istihdam etmek üzere",
        title, re.I,
    ))


def _listing_links(html):
    p = _HTML(); p.feed(html); p.close()
    links, seen = [], set()
    for href, label in p.links:
        if not href: continue
        url = urljoin(BASE_URL, href)
        if _listing_url(url) and url not in seen and _is_recruitment_listing(label):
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
        match = re.search(r"/page/(\d+)/?$", p.path, re.I)
        if match: nums.append(int(match.group(1)))
        for key in ("page", "paged", "sayfa"):
            nums += [int(x) for x in parse_qs(p.query).get(key, []) if x.isdigit()]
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


def _field_value(text, labels):
    label = "|".join(re.escape(x) for x in labels)
    match = re.search(rf"(?:{label})\s*[:：]\s*(.+?)(?=\s+(?:Kurum|KPSS|Min\.?\s*KPSS|Öğrenim|İstihdam|Son Başvuru|Başvuru)\s*[:：]|$)", text, re.I)
    return match.group(1).strip(" |·") if match else None


def _position_sections(blocks):
    """Read the source's explicitly numbered position headings and their own facts."""
    result = []
    for index, (tag, heading) in enumerate(blocks):
        if tag not in ("h2", "h3", "h4"):
            continue
        match = re.match(r"^\s*(\d+)\s*[.)-]\s*(.+?)\s+alımı\s*[–—-]\s*(\d+)\s*(?:kişi|personel)?\s*$", heading, re.I)
        if not match:
            continue
        stop = len(blocks)
        for j in range(index + 1, len(blocks)):
            next_tag, next_text = blocks[j]
            if next_tag in ("h2", "h3", "h4") and (
                re.match(r"^\s*\d+\s*[.)-]", next_text)
                or re.search(r"genel başvuru şartları|başvurular ne zaman|kpss puan şartı|başvuruda istenen belgeler", next_text, re.I)
            ):
                stop = j
                break
        section = " ".join(value for _, value in blocks[index + 1:stop])
        def pick(pattern):
            found = re.search(pattern, section, re.I)
            return re.sub(r"\s+", " ", found.group(1)).strip(" .;") if found else ""
        education = pick(r"Öğrenim şartı\s*:\s*(.*?)(?=\s+(?:KPSS puan türü|En az KPSS|Görev yeri|Kontenjan|Başvuru şartları)\s*:|$)")
        score_type = pick(r"KPSS puan türü\s*:\s*(.*?)(?=\s+(?:En az KPSS|Görev yeri|Kontenjan|Vardiyalı|Başvuru şartları)\s*:|$)")
        minimum = pick(r"En az KPSS puanı\s*:\s*(\d{2,3})")
        duty_place = pick(r"Görev yeri\s*:\s*(.*?)(?=\s+(?:Kontenjan|Başvuru şartları|Vardiyalı)\s*:|$)")
        conditions = []
        for pattern in (r"Vardiyalı çalışmaya engel durumu bulunmamak", r"[^.]{0,140}sertifika[^.]{0,140}", r"[^.]{0,140}mezunu olmak[^.]{0,140}"):
            found = re.findall(pattern, section, re.I)
            conditions.extend(re.sub(r"\s+", " ", x).strip() for x in found if x.strip())
        result.append({
            "title": re.sub(r"\s+", " ", match.group(2)).strip(),
            "vacancy": match.group(3),
            "education": education,
            "exam_type": score_type,
            "kpss_min_score": int(minimum) if minimum.isdigit() else None,
            "duty": duty_place[:1000],
            "other_conditions": "; ".join(dict.fromkeys(conditions))[:1200],
            "preferences": "",
        })
    return result[:50]


def _detail(url, card_label=""):
    if not _listing_url(url):
        raise ValueError("MemuRobotu ilan detay adresi geçersiz")
    html = _get(url)
    parser = _HTML()
    parser.feed(html)
    parser.close()
    blocks = parser.blocks
    text = " ".join(value for _, value in blocks)
    title = next((value for tag, value in blocks if tag == "h1"), None) or card_label or "Kamu personel alım ilanı"
    title = re.sub(r"\s+", " ", title).strip()[:240]

    institution = _field_value(text, ("Kurum",))
    if not institution:
        institution = next((label for _, label in parser.links
            if label and re.search(r"(?:ajans|üniversite|bakanlık|belediye|kurumu|müdürlüğü|başkanlığı|fakülte|genel müdürlük)", label, re.I)
            and len(label) > 5), None)
    institution = institution or "Kurum bilgisi kaynakta belirtilmemiş"
    if institution and len(institution) > 180:
        institution = institution[:180].strip()
    deadline = _date(_field_value(text, ("Son Başvuru", "Son başvuru tarihi")) or "")
    announcement_start = _html_publication_date(html, blocks, text)
    if not announcement_start:
        published_match = re.search(r"Yayınlanma\s*[:：]\s*(\d{1,2}\s+[A-Za-zÇĞİÖŞÜçğıöşü]+\s+20\d{2}|\d{1,2}[./-]\d{1,2}[./-]20\d{2})", text, re.I)
        if published_match:
            announcement_start = _date(published_match.group(1))
    application_start = None
    start_match = re.search(r"Başvurular?\s+(\d{1,2}\s+[A-Za-zÇĞİÖŞÜçğıöşü]+\s+20\d{2}|\d{1,2}[./-]\d{1,2}[./-]20\d{2})\s+tarihinde\s+başlay", text, re.I)
    if start_match:
        application_start = _date(start_match.group(1))
    if not application_start:
        application_start = _labeled_date(blocks, text, ("Başvuru başlangıç tarihi", "Başvuruların başlangıç tarihi", "Başlangıç tarihi"))
    application_end = deadline or _labeled_date(blocks, text, ("Son başvuru tarihi", "Son başvuru", "Başvuru bitiş tarihi"))

    score_types = sorted(set("P" + value for value in re.findall(r"\bKPSS\s*P\s*(\d{1,3})\b", text, re.I)))
    minimum_match = re.search(r"(?:Min\.?\s*KPSS|En az KPSS puanı|KPSS\s+taban\s+puanı|KPSS\s+puan\s+şartı)\s*[:：]?\s*(\d{2,3})", text, re.I)
    minimum_score = int(minimum_match.group(1)) if minimum_match else None
    education_value = _field_value(text, ("Öğrenim",))
    employment_value = _field_value(text, ("İstihdam",))
    category_text = ((employment_value or "") + " " + text).casefold()
    if "sözleşmeli" in category_text or "4/b" in text.casefold():
        recruitment_type = "Sözleşmeli Personel"
    elif "sürekli işçi" in category_text or re.search(r"\bişçi\b", category_text):
        recruitment_type = "İşçi"
    elif "akademik" in category_text:
        recruitment_type = "Akademik Personel"
    elif "memur" in category_text:
        recruitment_type = "Memur"
    else:
        recruitment_type = employment_value or "Personel Alımı"

    positions = _position_sections(blocks)
    position_table = _extract_position_details(html)
    if position_table and not positions:
        positions = position_table
    if positions:
        position_scores = set()
        for position in positions:
            position_scores.update("P" + value for value in re.findall(r"\bP\s*(\d{1,3})\b", str(position.get("exam_type") or ""), re.I))
        if position_scores:
            score_types = sorted(position_scores)
    vacancy_count = None
    count_match = re.search(r"\b(\d{1,4})\s+(?:sözleşmeli\s+)?(?:personel|kişi|işçi|memur)\s+alımı\b", title, re.I)
    if not count_match:
        count_match = re.search(r"toplam\s+(\d{1,4})\s+(?:personel|kişi|işçi|memur)", text, re.I)
    if count_match:
        vacancy_count = int(count_match.group(1))
    if positions:
        totals = sum(int(re.search(r"\d+", str(item.get("vacancy") or "")).group()) for item in positions
                     if re.search(r"\d+", str(item.get("vacancy") or "")))
        if totals:
            vacancy_count = totals

    rules = {}
    if score_types:
        rules["kpss_score_types"] = score_types
    if minimum_score is not None:
        rules["kpss_min_score"] = minimum_score
    if education_value and not positions:
        rules["education_levels"] = [x.strip() for x in re.split(r"[,;/–-]", education_value) if x.strip()]
    if positions:
        rules["position_details"] = positions
        rules.pop("education_levels", None)
    year_match = re.search(r"(\d{4})\s+KPSS", text, re.I)
    if year_match:
        rules["kpss_year"] = int(year_match.group(1))

    official_url = None
    application_url = None
    pdf_url = None
    for href, label in parser.links:
        if not href:
            continue
        target = urljoin(url, href)
        parsed = urlparse(target)
        if parsed.scheme != "https":
            continue
        label_fold = (label or "").casefold()
        if parsed.hostname in {"api.memurobotu.com", "www.memurobotu.com"} and (
                parsed.path.casefold().endswith(".pdf") or "pdf" in label_fold):
            pdf_url = target
        if any(host in (parsed.hostname or "") for host in ("kariyerkapisi.gov.tr", "isealimkariyerkapisi.cbiko.gov.tr", "iskur.gov.tr", "turkiye.gov.tr")):
            application_url = target
        if _is_official_host(parsed.hostname) and parsed.hostname not in HOSTS:
            if parsed.path.casefold().endswith(".pdf"):
                pdf_url = target
            if not official_url and (("resm" in label_fold and ("ilan" in label_fold or "duyuru" in label_fold))
                                     or parsed.path.casefold().endswith(".pdf")):
                official_url = target
            elif not official_url and not any(host in (parsed.hostname or "") for host in ("kariyerkapisi.gov.tr", "turkiye.gov.tr")):
                official_url = target

    # Prefer the source's semantic notice container; fall back to structured page blocks.
    article_content = _ArticleContent()
    article_content.feed(html)
    article_content.close()
    description = article_content.html()
    if not description:
        safe_blocks = []
        for tag, value in blocks:
            if tag in {"h1", "h2", "h3", "h4", "h5", "h6", "p", "li", "dt", "dd", "th", "td"}:
                safe_tag = "li" if tag == "li" else ("p" if tag in {"dt", "dd", "th", "td"} else tag)
                safe_blocks.append(f"<{safe_tag}>{html.escape(value)}</{safe_tag}>")
        description = "".join(safe_blocks)[:40000]

    city = None
    city_match = re.search(r"\b(Adana|Ankara|Antalya|Aydın|Bursa|Denizli|Diyarbakır|Erzurum|Eskişehir|Gaziantep|İstanbul|İzmir|Kayseri|Konya|Kütahya|Malatya|Manisa|Mersin|Muğla|Samsun|Trabzon|Van)\b", institution, re.I)
    if city_match:
        city = city_match.group(1)

    return {
        "title": title, "institution": institution, "description": description,
        "source_url": url, "source_reference_url": url, "source_name": "MemuRobotu",
        "official_url": official_url, "pdf_url": pdf_url,
        "summary_source": None, "eligibility_rules": rules,
        "city": city, "deadline": application_end or deadline,
        "announcement_start_date": announcement_start,
        "application_start_date": application_start,
        "application_end_date": application_end,
        "positions": [x.get("title") for x in positions if x.get("title")],
        "recruitment_type": recruitment_type, "vacancy_count": vacancy_count,
        "application_method": application_url,
        "last_checked_at": checked_at(),
        "_invalid_announcement_start_date": bool(announcement_start and application_end and announcement_start > application_end),
    }

def fetch_memuralim_announcements(progress_callback=None):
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
            pass

    max_page = 1
    # The index page exposes pagination links such as /page/14/. Use that bound;
    # if absent, stop on the first genuinely empty page.
    try:
        first_html = _get(page_url(1))
        first_links, first_parser = _listing_links(first_html)
        max_page = max(1, _pages(first_parser))
        for url, label in first_links:
            if url not in seen:
                seen.add(url)
                found.append((url, label))
        report("listing", 5, 1, max_page, len(found))
    except Exception as exc:
        _LAST_STATUS["MEMURALIM"] = {"last_checked_at": checked_at(), "last_result": "error",
            "candidates_found": 0, "error": f"{type(exc).__name__}: {str(exc)[:300]}"}
        raise

    pages_checked = 1
    for page in range(2, min(max_page, MAX_PAGES) + 1):
        try:
            html = _get(page_url(page))
            links, _ = _listing_links(html)
            pages_checked += 1
            for url, label in links:
                if url not in seen:
                    seen.add(url)
                    found.append((url, label))
            report("listing", 5 + 15 * page / max_page, page, max_page, len(found))
            if not links:
                break
            time.sleep(0.08)
        except Exception as exc:
            errors.append(f"Sayfa {page}: {type(exc).__name__}: {str(exc)[:180]}")
            break

    if not found:
        raise RuntimeError("MemuRobotu ilan listesinde detay bağlantısı bulunamadı")

    rows = [None] * len(found)
    report("details", 20, 0, len(found), len(found))
    with ThreadPoolExecutor(max_workers=6) as pool:
        tasks = {pool.submit(_detail, url, label): i for i, (url, label) in enumerate(found)}
        completed = 0
        for task in as_completed(tasks):
            index = tasks[task]
            url, label = found[index]
            try:
                rows[index] = task.result()
            except Exception as exc:
                errors.append(f"Detay {url}: {type(exc).__name__}: {str(exc)[:180]}")
                rows[index] = {
                    "title": (label or "Kamu personel alım ilanı")[:240],
                    "institution": "Kurum bilgisi kaynakta doğrulanamadı",
                    "description": "İlan listesinde bulundu; detay sayfası bu taramada okunamadı.",
                    "source_url": url, "source_reference_url": url, "source_name": "MemurAlım",
                    "official_url": None, "pdf_url": None, "eligibility_rules": {},
                    "city": None, "deadline": None, "announcement_start_date": None,
                    "application_start_date": None, "application_end_date": None,
                    "positions": [], "recruitment_type": None, "vacancy_count": None,
                    "application_method": None, "last_checked_at": checked_at(),
                }
            completed += 1
            report("details", 20 + 60 * completed / max(1, len(found)), completed, len(found), len(found))

    candidates = [item for item in rows if item]
    complete = bool(candidates) and pages_checked == max_page and not errors
    _LAST_STATUS["MEMURALIM"] = {
        "last_checked_at": checked_at(),
        "last_result": "success" if complete else "partial",
        "progress": 85, "stage": "ready",
        "candidates_found": len(candidates),
        "total_count": len(candidates),
        "pages_checked": pages_checked, "pages_expected": max_page,
        "error": None if complete else (" | ".join(errors) if errors else
            f"Sayfa kontrolü {pages_checked}/{max_page}; bulunan ilan {len(candidates)}."),
        "sort": "source_default",
    }
    report("ready", 85, len(candidates), len(candidates), len(candidates))
    return candidates


def fetch_memurobotu_announcements(progress_callback=None):
    """Backward-compatible name; the active collector is MemurAlım."""
    return fetch_memuralim_announcements(progress_callback)


def source_status():
    item = SOURCES["MEMURALIM"]
    last = _LAST_STATUS.get("MEMURALIM", {})
    return [{
        "key": "MEMURALIM", "name": item["name"], "url": item["url"], "mode": item["mode"],
        "last_checked_at": last.get("last_checked_at"),
        "last_result": last.get("last_result", "not_checked"),
        "candidates_found": last.get("candidates_found", 0),
        "total_count": last.get("total_count"),
        "pages_checked": last.get("pages_checked", 0),
        "pages_expected": last.get("pages_expected"),
        "error": last.get("error"), "sort": last.get("sort", "source_default"),
    }]


def fetch_ilan_gov_announcements():
    return fetch_memuralim_announcements()


def fetch_all_announcements():
    return fetch_memuralim_announcements()


# Keep legacy imports working while all routes now use MemuRobotu.
def fetch_ilan_gov_announcements():
    return fetch_memurobotu_announcements()


def fetch_all_announcements():
    return fetch_memurobotu_announcements()
