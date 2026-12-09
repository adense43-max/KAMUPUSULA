"""MemurJet public listing collector for KamuPusula.

Reads public listing pages and detail-page information cards. PDF cards and
PDF URLs are intentionally ignored. No login, paywall, or access-control
circumvention is attempted.
"""
import html
import re
import time
from datetime import datetime, timezone
from html.parser import HTMLParser
from urllib.parse import urljoin, urlparse, parse_qs
from urllib.request import Request, build_opener

BASE_URL = "https://www.memurjet.com/is-ilanlari"
HOSTS = {"www.memurjet.com", "memurjet.com"}
SOURCE_NAME = "MemurJet – Kamu personel ilanları"
MAX_PAGES = 500
MAX_LISTINGS = 5000
MAX_HTML_BYTES = 5_000_000
_SESSION = build_opener()
_LAST_STATUS = {"status": "idle", "checked_at": None, "found": 0, "errors": []}


def checked_at():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class _Page(HTMLParser):
    """Collect semantic text, links and heading-delimited sections."""
    SKIP = {"script", "style", "noscript", "svg", "iframe", "template"}
    BLOCK = {"p", "li", "dt", "dd", "td", "th", "time", "span"}
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.links = []
        self.controls = []
        self.events = []
        self.blocks = []
        self.headings = []
        self.current_link = None
        self.link_text = []
        self.current_block = None
        self.block_text = []
        self.current_heading = None
        self.heading_text = []
        self.skip_depth = 0
        self._section = None
        self.sections = []
        self._section_parts = []
        self._all = []
        self.table_rows = []
        self._table_row = None
        self._table_cell = None
    def handle_starttag(self, tag, attrs):
        tag = tag.lower()
        attrs = dict(attrs)
        if tag in {"button", "form"}:
            metadata = {key:value for key,value in attrs.items()
                        if key in {"id","class","onclick","action","method","formaction"}
                        or key.startswith("data-") or key.startswith("hx-")}
            if metadata:
                self.controls.append({"tag":tag, **metadata})
        if self.skip_depth:
            if tag not in {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "param", "source", "track", "wbr"}:
                self.skip_depth += 1
            return
        classes = (attrs.get("class") or "").casefold()
        element_id = (attrs.get("id") or "").casefold()
        ui_container = re.search(
            r"(?:^|[\s_-])(?:filters?|filter-bar|filter-tabs|tabs|tab-list|pagination|pager|toolbar|search-tools|position-filters|education-filters|category-filters|listing-count|result-count)(?:$|[\s_-])",
            classes + " " + element_id
        )
        if tag in self.SKIP or ui_container:
            self._flush_block()
            self.skip_depth = 1
            return
        if tag == "tr":
            self._flush_table_row()
            self._table_row = []
        if tag in {"td", "th"} and self._table_row is not None:
            self._flush_table_cell()
            self._table_cell = []
        if tag == "a":
            self._flush_link()
            self.current_link = attrs.get("href")
            self.link_text = []
        if tag in self.BLOCK:
            self._flush_block()
            self.current_block = tag
            self.block_text = []
        if tag in {"h1", "h2", "h3", "h4", "h5", "h6"}:
            self._flush_block()
            self._flush_heading()
            self.current_heading = tag
            self.heading_text = []
    def handle_endtag(self, tag):
        tag = tag.lower()
        if self.skip_depth:
            self.skip_depth = max(0, self.skip_depth - 1)
            return
        if tag in {"td", "th"}: self._flush_table_cell()
        if tag == "tr": self._flush_table_row()
        if tag == "a": self._flush_link()
        if tag in self.BLOCK: self._flush_block()
        if tag in {"h1", "h2", "h3", "h4", "h5", "h6"}: self._flush_heading()
    def handle_data(self, data):
        if self.skip_depth: return
        value = " ".join((data or "").split())
        if not value: return
        self._all.append(value)
        if self._table_cell is not None: self._table_cell.append(value)
        if self.current_link is not None: self.link_text.append(value)
        if self.current_block is not None: self.block_text.append(value)
        if self.current_heading is not None: self.heading_text.append(value)
        elif self._section is not None and self.current_block is None:
            # Avoid adding raw text fragments when the same text is collected
            # again as a semantic block (p, span, li, dt, dd, etc.).
            self._section_parts.append(value)
    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        self.handle_endtag(tag)
    def close(self):
        super().close()
        self._flush_link()
        self._flush_block()
        self._flush_heading()
        self._flush_section()
        self._flush_table_row()
    def _flush_table_cell(self):
        if self._table_cell is not None:
            value = _clean(" ".join(self._table_cell))
            if value and self._table_row is not None:
                self._table_row.append(value)
        self._table_cell = None
    def _flush_table_row(self):
        self._flush_table_cell()
        if self._table_row:
            self.table_rows.append(list(self._table_row))
        self._table_row = None
    def _flush_link(self):
        if self.current_link is not None:
            label = " ".join(self.link_text).strip()
            self.links.append((self.current_link, label))
            self.events.append(("link", self.current_link, label))
        self.current_link, self.link_text = None, []
    def _flush_block(self):
        value = " ".join(self.block_text).strip()
        if value:
            self.blocks.append((self.current_block or "", value))
            if self._section is not None: self._section_parts.append(value)
        self.current_block, self.block_text = None, []
    def _flush_heading(self):
        value = " ".join(self.heading_text).strip()
        if value:
            self._flush_section()
            self.headings.append((self.current_heading, value))
            self.events.append(("heading", value))
            self._section = value
        self.current_heading, self.heading_text = None, []
    def _flush_section(self):
        if self._section:
            values = []
            for part in self._section_parts:
                part = re.sub(r"\s+", " ", part).strip()
                if part and (not values or values[-1].casefold() != part.casefold()):
                    values.append(part)
            joined = " ".join(values).casefold()
            # Education chips and result counters belong to the source site's
            # filter toolbar, not to the actual recruitment requirements.
            if re.search(r"\btümü\b", joined) and re.search(r"\d+\s+pozisyon\b", joined):
                ui_labels = {"tümü", "lisans", "ortaöğretim", "ön lisans"}
                values = [v for v in values if v.casefold() not in ui_labels
                          and not re.search(r"^\d+\s+pozisyon(?:\s*[·•|/]\s*\d+)?$", v, re.I)]
            unique, seen = [], set()
            for value in values:
                key = value.casefold()
                if key not in seen:
                    seen.add(key)
                    unique.append(value)
            self.sections.append({"title": self._section, "content": unique[:300]})
        self._section, self._section_parts = None, []


def _get(url, timeout=20):
    parsed = urlparse(url)
    if parsed.scheme != "https" or parsed.hostname not in HOSTS or parsed.username or parsed.password:
        raise ValueError("Yalnızca herkese açık MemurJet HTTPS sayfaları okunabilir.")
    req = Request(url, headers={
        "User-Agent": "KamuPusula/1.0 (+public listing source integration)",
        "Accept": "text/html,application/xhtml+xml",
        "Accept-Language": "tr-TR,tr;q=0.9",
    })
    with _SESSION.open(req, timeout=timeout) as response:
        final = urlparse(response.geturl())
        if response.status != 200 or final.scheme != "https" or final.hostname not in HOSTS:
            raise RuntimeError(f"MemurJet sayfası HTTP {response.status}")
        content_type = response.headers.get("Content-Type", "").lower()
        if "html" not in content_type:
            raise RuntimeError("MemurJet yanıtı HTML değil.")
        raw = response.read(MAX_HTML_BYTES + 1)
    if len(raw) > MAX_HTML_BYTES:
        raise RuntimeError("MemurJet sayfası izin verilen boyutu aşıyor.")
    return raw.decode("utf-8", "replace")


def _clean(value):
    value = html.unescape(re.sub(r"<[^>]+>", " ", str(value or "")))
    return re.sub(r"\s+", " ", value).strip()


def _is_ui_noise(value):
    """Reject promotional widgets and page controls, never recruitment conditions."""
    text = _clean(value).casefold()
    patterns = (
        r"tüm pozisyonları göster(?:\s*\(\d+\))?",
        r"yeni ilanları ilk sen gör",
        r"ilgilendiğin kadrolar için anlık bildirim al",
        r"uygulamayı indir",
        r"bildirimleri aç",
        r"bu ilan hakkında soru sor",
        r"forumda sor",
        r"pdf\s*[·|•-]?\s*\d+\s*sayfa",
        r"uygulamada açılır",
    )
    return not text or any(re.search(pattern, text, re.I) for pattern in patterns)


def _listing_url(value):
    parsed = urlparse(value)
    match = re.match(r"^/is-ilanlari/([^/]+)/?$", parsed.path, re.I)
    if parsed.scheme != "https" or parsed.hostname not in HOSTS or not match:
        return False
    slug = match.group(1).casefold()
    # Exclude role/city category pages (e.g. /beden-iscisi, /teknisyen).
    # Detail slugs normally carry an institution, an announcement verb, or a count.
    return len(slug) >= 18 and bool(re.search(r"\d|al[ıi]m|alacak|personel|memur|işçi", slug, re.I))


def _is_pdf_card(label, href):
    text = (str(label or "") + " " + str(href or "")).casefold()
    return bool(re.search(r"resm[iî]\s+belge|belgeyi\s+gör|kurumun\s+as[ıi]l\s+ilan\s+metni|\.pdf(?:$|[?#])", text))


def _list_page(url):
    page = _Page()
    page.feed(_get(url))
    page.close()
    links, seen, next_pages = [], set(), []
    query = parse_qs(urlparse(url).query)
    current = 1
    for key in ("sayfa", "page", "paged"):
        values = query.get(key) or []
        if values and str(values[0]).isdigit():
            current = int(values[0])
            break
    indexed = []
    pagination_indexes = []
    for index, (href, label) in enumerate(page.links):
        absolute = urljoin(BASE_URL, href or "")
        parsed = urlparse(absolute)
        if parsed.hostname in HOSTS:
            for key in ("sayfa", "page", "paged"):
                for number in parse_qs(parsed.query).get(key, []):
                    if number.isdigit() and int(number) > current:
                        next_pages.append((int(number), absolute))
                        pagination_indexes.append(index)
        if re.search(r"sonraki\s+\d+\s+ilan", str(label or ""), re.I):
            pagination_indexes.append(index)
        indexed.append((absolute, label))
    # The open-list cards end at the next-page control. The page may then
    # append recently closed notices, which must not be re-imported as open jobs.
    closed_heading_link_count = None
    link_count = 0
    for event in page.events:
        if event[0] == "heading" and re.search(r"yakın zamanda kapanan|kapanan ilanlar", event[1], re.I):
            closed_heading_link_count = link_count
            break
        if event[0] == "link":
            link_count += 1
    cutoffs = list(pagination_indexes)
    if closed_heading_link_count is not None:
        cutoffs.append(closed_heading_link_count)
    cutoff = min(cutoffs) if cutoffs else len(indexed)
    for absolute, label in indexed[:cutoff]:
        clean_label = _clean(label)
        is_notice = bool(re.search(r"al[ıi]m[ıi]?|alacak|personel|memur|i[sş]çi|zab[ıi]ta|öğretim (?:üyesi|elemanı)", clean_label, re.I))
        is_closed = bool(re.search(r"başvuru(?:su)?\s+(?:süresi\s+)?sona\s+erdi|başvurular\s+kapandı|başvuru\s+kapandı", clean_label, re.I))
        is_category = bool(re.search(r"(?:il|şehir|kurum|pozisyon)\s+i[sş] ilanlar[ıi]$", clean_label, re.I))
        if _listing_url(absolute) and absolute not in seen and clean_label and is_notice and not is_closed and not is_category:
            seen.add(absolute)
            links.append((absolute, clean_label))
    page_text = " ".join(page._all)
    count_match = re.search(r"başvurusu\s+açık\s+ilan\s+(\d[\d.,]*)", page_text, re.I)
    if not count_match:
        count_match = re.search(r"(\d[\d.,]*)\s+başvurusu\s+açık\s+ilan", page_text, re.I)
    total = int(re.sub(r"\D", "", count_match.group(1))) if count_match else None
    next_page_url = min(next_pages, key=lambda item:item[0])[1] if next_pages else None
    has_more = "daha fazla ilan göster" in page_text.casefold()
    return links, next_page_url, total, has_more, page.controls[:12]

def _date(value):
    value = str(value or "")
    patterns = [
        (r"\b(20\d{2})[-/.](\d{1,2})[-/.](\d{1,2})\b", "ymd"),
        (r"\b(\d{1,2})[./-](\d{1,2})[./-](20\d{2})\b", "dmy"),
    ]
    for pattern, kind in patterns:
        match = re.search(pattern, value)
        if match:
            try:
                a, b, c = map(int, match.groups())
                year, month, day = (a, b, c) if kind == "ymd" else (c, b, a)
                return datetime(year, month, day).date().isoformat()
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


def _find_section(sections, *terms):
    for section in sections:
        title = section["title"].casefold()
        if any(term in title for term in terms):
            return section
    return None


def _first_value(text, pattern):
    match = re.search(pattern, text or "", re.I)
    return _clean(match.group(1)) if match else None


def _date_after_label(text, label, following_labels=()):
    """Return a date only when it immediately follows the requested source label."""
    date_token = (
        r"(20\d{2}[-/.]\d{1,2}[-/.]\d{1,2}|"
        r"\d{1,2}[./-]\d{1,2}[./-]20\d{2}|"
        r"\d{1,2}\s+[a-zçğıöşü]+\s+20\d{2})"
    )
    pattern = rf"(?:^|\s){re.escape(label)}(?:\s+tarihi)?\s*[:：-]?\s*({date_token})(?!\d)"
    match = re.search(pattern, text or "", re.I)
    return _date(match.group(1)) if match else None


def _is_position_title(value):
    value = _clean(value)
    return bool(re.match(
        r"^(?:destek\s+personel(?:i|leri)|bilgisayar\s+mühendisi|"
        r"mühendis|mimar|tekniker|teknisyen|memur|uzman(?:\s+yardımcısı)?|"
        r"şoför|aşçı|hemşire|ebe|öğretmen|avukat|operatör|zabıta|itfaiye|"
        r"koruma\s+ve\s+güvenlik\s+görevlisi|büro\s+personel(?:i|leri)|"
        r"profesör|doçent|öğretim\s+görevlisi|araştırma\s+görevlisi|dr\.?\s+öğretim\s+üyesi|"
        r"işçi|hizmetli)\b",
        value, re.I
    ))


# City is accepted only when it matches a Turkish province name. Searching the
# flattened page for arbitrary text after "İl" can capture unrelated content.
_TURKISH_PROVINCES = (
    "Adana", "Adıyaman", "Afyonkarahisar", "Ağrı", "Aksaray", "Amasya",
    "Ankara", "Antalya", "Ardahan", "Artvin", "Aydın", "Balıkesir",
    "Bartın", "Batman", "Bayburt", "Bilecik", "Bingöl", "Bitlis",
    "Bolu", "Burdur", "Bursa", "Çanakkale", "Çankırı", "Çorum",
    "Denizli", "Diyarbakır", "Düzce", "Edirne", "Elazığ", "Erzincan",
    "Erzurum", "Eskişehir", "Gaziantep", "Giresun", "Gümüşhane",
    "Hakkari", "Hatay", "Iğdır", "Isparta", "İstanbul", "İzmir",
    "Kahramanmaraş", "Karabük", "Karaman", "Kars", "Kastamonu",
    "Kayseri", "Kırıkkale", "Kırklareli", "Kırşehir", "Kilis",
    "Kocaeli", "Konya", "Kütahya", "Malatya", "Manisa", "Mardin",
    "Mersin", "Muğla", "Muş", "Nevşehir", "Niğde", "Ordu",
    "Osmaniye", "Rize", "Sakarya", "Samsun", "Siirt", "Sinop",
    "Sivas", "Şanlıurfa", "Şırnak", "Tekirdağ", "Tokat", "Trabzon",
    "Tunceli", "Uşak", "Van", "Yalova", "Yozgat", "Zonguldak",
)
_CITY_LABEL = re.compile(r"^(?:çalışma yeri|görev yeri|il|şehir)\s*[:：]?\s*(.*)$", re.I)
_OTHER_FACT_LABEL = re.compile(
    r"^(?:kurum|ilan sahibi|kadro|kontenjan|istihdam(?: türü)?|çalışma şekli|"
    r"çalışma düzeni|kpss|başlangıç|son başvuru|başvuru tarihi)\s*[:：]?", re.I
)


def _extract_city(page):
    province_pattern = re.compile(
        r"(?<![\wçğıöşü])(" +
        "|".join(re.escape(x) for x in sorted(_TURKISH_PROVINCES, key=len, reverse=True)) +
        r")(?![\wçğıöşü])", re.I
    )

    def provinces(value):
        found = []
        for match in province_pattern.finditer(_clean(value)):
            canonical = next((name for name in _TURKISH_PROVINCES
                              if name.casefold() == match.group(1).casefold()), None)
            if canonical and canonical not in found:
                found.append(canonical)
        return found

    blocks = [_clean(value) for _, value in page.blocks if _clean(value)]
    for index, block in enumerate(blocks):
        label = _CITY_LABEL.match(block)
        if not label:
            continue
        candidates = [label.group(1)]
        if not label.group(1).strip():
            for following in blocks[index + 1:index + 2]:
                if _OTHER_FACT_LABEL.match(following) or _CITY_LABEL.match(following):
                    break
                candidates.append(following)
        matches = provinces(" ".join(candidates))
        if matches:
            return ", ".join(matches)
    return None


def _extract_kpss_facts(page, text_all):
    """Extract KPSS score types only when explicitly attached to a KPSS label."""
    # Ignore flattened page chrome and navigation. Use semantic announcement
    # blocks plus the content of requirement-related sections only.
    semantic_blocks = [
        _clean(value) for tag, value in page.blocks
        if tag in {"p", "li", "dd", "td", "th"} and _clean(value)
    ]
    relevant_sections = []
    for section in page.sections:
        heading = _clean(section.get("title") or "")
        if re.search(r"kpss|başvuru şart|genel şart|aranan şart|pozisyon|kadro", heading, re.I):
            relevant_sections.extend([heading] + [_clean(value) for value in section.get("content", []) if _clean(value)])
    text = _clean(" ".join(semantic_blocks + relevant_sections))
    result = {}
    score_types = []

    def add_types(value):
        for match in re.finditer(r"(?<![A-Z0-9])P\d{1,3}(?![A-Z0-9])", str(value or ""), re.I):
            score = match.group(0).upper()
            if score not in score_types:
                score_types.append(score)

    # A score type must immediately follow the KPSS label. Do not scan a broad
    # window around every P-number: unrelated P3/P93/P94 mentions elsewhere on
    # the page are not the requirement for this announcement.
    direct = re.compile(
        r"\bKPSS\b\s*(?:(?:puan\s*türü|puanı|puan\s*şartı)\s*)?[:：-]?\s*"
        r"((?:P\d{1,3})(?:\s*(?:,|/|;|ve|&|-)\s*P\d{1,3})*)",
        re.I
    )
    for match in direct.finditer(text):
        add_types(match.group(1))

    # Also support explicit reverse wording such as "P3 puan türü".
    for match in re.finditer(r"\b(P\d{1,3})\s+puan\s+türü\b", text, re.I):
        before = text[max(0, match.start() - 32):match.start()]
        if re.search(r"\bKPSS\b", before, re.I):
            add_types(match.group(1))

    # Some source cards render "KPSS Puanı" and its value in adjacent spans.
    # Read only the immediately following block, not several unrelated blocks.
    blocks = [_clean(value) for _, value in page.blocks if _clean(value)]
    for index, block in enumerate(blocks[:-1]):
        if re.fullmatch(r"KPSS(?:\s+puanı|\s+puan türü|\s+puan şartı)?\s*[:：-]?", block, re.I):
            following = blocks[index + 1]
            if re.fullmatch(r"(?:P\d{1,3})(?:\s*(?:,|/|;|ve|&)\s*P\d{1,3})*", following, re.I):
                add_types(following)

    if score_types:
        result["kpss_score_types"] = score_types
        result["kpss_score_type"] = ", ".join(score_types)

    # Thresholds must also be attached to a KPSS statement.
    threshold_patterns = (
        r"\bKPSS\b[^.!?]{0,55}?(?:en\s*az|asgari|taban|minimum)\s*[:：]?\s*(\d{2}(?:[.,]\d+)?)",
        r"\bKPSS\b[^.!?]{0,35}?(?:P\d{1,3}\s*)?(\d{2}(?:[.,]\d+)?)\s*puan",
    )
    for pattern in threshold_patterns:
        match = re.search(pattern, text, re.I)
        if match:
            try:
                score = float(match.group(1).replace(",", "."))
                if 50 <= score <= 100:
                    result["kpss_min_score"] = str(int(score) if score.is_integer() else score)
                    break
            except ValueError:
                pass
    if "kpss_min_score" not in result:
        for index, block in enumerate(blocks[:-2]):
            if re.fullmatch(r"KPSS(?:\\s+puanı|\\s+puan türü|\\s+puan şartı)?\\s*[:：-]?", block, re.I):
                score_block = blocks[index + 2]
                if re.fullmatch(r"\\d{2}(?:[.,]\\d+)?", score_block):
                    try:
                        score = float(score_block.replace(",", "."))
                        if 50 <= score <= 100:
                            result["kpss_min_score"] = str(int(score) if score.is_integer() else score)
                            break
                    except ValueError:
                        pass

    year_match = re.search(r"\bKPSS\b[^.!?]{0,100}?\b(20\d{2})\b", text, re.I)
    if year_match:
        result["kpss_year"] = year_match.group(1)
    return result

def _extract_position_table_details(table_rows):
    """Convert source HTML table rows into structured position records."""
    aliases = {
        "position": ("ünvan", "unvan", "pozisyon", "kadro adı", "kadro unvanı", "görev"),
        "vacancy_count": ("kadro", "kontenjan", "kişi sayısı", "alınacak kişi", "adet"),
        "education_levels": ("öğrenim", "ogrenim", "eğitim", "egitim", "öğrenim durumu"),
        "departments": ("aranan bölüm", "bölüm", "program", "alan", "anabilim dalı"),
        "exam_type": ("sınav", "sinav", "kpss puan türü", "puan türü"),
        "kpss_min_score": ("asgari kpss", "taban puan", "minimum puan"),
    }
    for start, raw_header in enumerate(table_rows or []):
        header = [_clean(cell).casefold().strip(" :") for cell in raw_header]
        indexes = {}
        for field, names in aliases.items():
            for index, label in enumerate(header):
                if any(label == name or label.startswith(name + " ") for name in names):
                    indexes[field] = index
                    break
        if "position" not in indexes or "vacancy_count" not in indexes:
            continue
        results = []
        for raw_row in table_rows[start + 1:]:
            cells = [_clean(cell) for cell in raw_row]
            if len(cells) <= max(indexes.values(), default=-1):
                continue
            title = cells[indexes["position"]]
            if not title:
                continue
            count_raw = cells[indexes["vacancy_count"]]
            count_match = re.search(r"\d[\d.,]*", count_raw)
            count = int(re.sub(r"\D", "", count_match.group(0))) if count_match else count_raw
            item = {"position": title, "vacancy_count": count}
            for field in ("education_levels", "departments", "exam_type", "kpss_min_score"):
                index = indexes.get(field)
                if index is not None and index < len(cells) and cells[index]:
                    item[field] = cells[index]
            # Normalize score-type cells into the canonical field consumed by
            # eligibility and filtering. Preserve the source cell as well.
            if item.get("exam_type"):
                codes = list(dict.fromkeys(re.findall(r"(?<![A-Z0-9])P(?:3|93|94)(?![A-Z0-9])", item["exam_type"].upper())))
                if codes:
                    item["kpss_score_types"] = codes
                    item["exam_type"] = "KPSS " + ", ".join(codes)
            other = [cell for index, cell in enumerate(cells)
                     if index not in set(indexes.values()) and cell]
            if other:
                item["duty"] = " · ".join(other)
            results.append(item)
        if results:
            return results
    return []


def _extract_position_details(position_section):
    """Keep education and KPSS conditions attached to the position they describe."""
    if not position_section:
        return []
    values = [_clean(value) for value in position_section.get("content", []) if _clean(value)]
    entries = []
    current = None

    def finish():
        if not current:
            return
        record = {"position": current["position"]}
        for key in ("education_levels", "departments", "kpss_score_types"):
            if current[key]:
                record[key] = list(dict.fromkeys(current[key]))
        joined = " ".join(current.get("_raw", []))
        # Source cards sometimes place the score type and its numeric threshold
        # in adjacent spans (for example, separate "P94" and "50" blocks).
        if current["kpss_min_score"] is None:
            compact = re.search(r"\b(P\d{1,3})\s*(?:≥|>=|>|en az|asgari|taban|minimum|:)?\s*(\d{2,3})\b", joined, re.I)
            if compact:
                code = compact.group(1).upper()
                if code not in record.get("kpss_score_types", []):
                    record.setdefault("kpss_score_types", []).append(code)
                score = int(compact.group(2))
                if 0 <= score <= 100:
                    record["kpss_min_score"] = str(score)
        if current["kpss_min_score"] is not None:
            record["kpss_min_score"] = current["kpss_min_score"]
        entries.append(record)

    for value in values:
        if _is_position_title(value):
            finish()
            current = {
                "position": value, "education_levels": [], "departments": [],
                "kpss_score_types": [], "kpss_min_score": None, "_raw": [],
            }
            continue
        if current is None:
            continue
        current["_raw"].append(value)
        score_matches = re.finditer(
            r"(?<![A-Z0-9])(P\d{1,3})(?![A-Z0-9])\s*(?:(?:puan(?:ı)?|puan türü)\s*)?(?:≥|>=|>|en az|asgari|taban|minimum)\s*(\d{2,3}(?:[.,]\d+)?)",
            value, re.I
        )
        for match in score_matches:
            code = match.group(1).upper()
            if code not in current["kpss_score_types"]:
                current["kpss_score_types"].append(code)
            try:
                score = float(match.group(2).replace(",", "."))
                if 0 <= score <= 100:
                    current["kpss_min_score"] = str(int(score) if score.is_integer() else score)
            except ValueError:
                pass
        if not current["kpss_score_types"]:
            code_match = re.search(r"\b(?:KPSS\s*)?(P\d{1,3})\b", value, re.I)
            if code_match and re.search(r"(?:≥|>=|>|en az|asgari|taban|minimum|\bpuan\b)", value, re.I):
                current["kpss_score_types"].append(code_match.group(1).upper())
                score_match = re.search(r"(?:≥|>=|>|en az|asgari|taban|minimum|:)?\s*(\d{2,3}(?:[.,]\d+)?)\s*(?:puan)?\b", value[code_match.end():], re.I)
                if score_match:
                    try:
                        score = float(score_match.group(1).replace(",", "."))
                        if 0 <= score <= 100:
                            current["kpss_min_score"] = str(int(score) if score.is_integer() else score)
                    except ValueError:
                        pass
        folded = value.casefold()
        if re.search(r"ortaöğretim|ortaogretim|lise", folded):
            current["education_levels"].append(value)
        elif re.search(r"ön\s*lisans|önlisans", folded):
            current["education_levels"].append(value)
        elif re.search(r"lisans", folded) and not re.search(r"mühendisliği|muhendisligi|bölümü|bolumu|programı|programi", folded):
            current["education_levels"].append(value)
        elif re.search(r"mühendisliği|muhendisligi|bölümü|bolumu|programı|programi|fakültesi|fakultesi", folded):
            current["departments"].append(value)
    finish()
    return entries


def _detail(url, listing_title):
    page = _Page()
    page.feed(_get(url))
    page.close()
    title = next((value for tag, value in page.headings if tag == "h1"), None) or listing_title
    # Strip PDF/PRO controls and their links. Their existence is not represented as
    # a downloadable asset, and no attempt is made to fetch gated documents.
    links = []
    for href, label in page.links:
        absolute = urljoin(url, href or "")
        if _is_pdf_card(label, absolute) or _is_ui_noise(label): continue
        if absolute.startswith("https://") and urlparse(absolute).hostname:
            links.append({"label": _clean(label), "url": absolute})
    sections = []
    for section in page.sections:
        heading = _clean(section["title"])
        if _is_pdf_card(heading, ""): continue
        if re.search(r"benzer ilan|ilgili ilan|il il kamu|son dakika|haberler|kategoriler|şehirler|hakkımızda|iletişim|gizlilik|kullanım şart", heading, re.I): continue
        if _is_ui_noise(heading): continue
        content = [_clean(x) for x in section["content"] if _clean(x) and not _is_ui_noise(x)]
        content = [x for x in content if not _is_pdf_card(x, "")]
        if content:
            sections.append({"title": heading, "content": content})
    text_all = " ".join(page._all)
    intro = ""
    for tag, value in page.blocks:
        if tag == "p" and len(value) > 50:
            intro = value
            break
    # Top-of-page fact cards vary by announcement. Keep only facts that are
    # explicitly present in the page text; never manufacture empty cards.
    facts = {}
    patterns = {
        "vacancy_count": r"(?:Kadro|Kontenjan)\s*[:：]?\s*(\d[\d.]*)\s*(?:kişi|kadro)?",
        "recruitment_type": r"(?:İstihdam|İstihdam türü)\s*[:：]?\s*([^|]{2,80}?)(?=\s+(?:Çalışma şekli|KPSS|Başlangıç|Son başvuru)|$)",
        "work_type": r"(?:Çalışma şekli|Çalışma düzeni)\s*[:：]?\s*([^|]{2,80}?)(?=\s+(?:KPSS|İstihdam|Başlangıç|Son başvuru)|$)",
    }
    for key, pattern in patterns.items():
        value = _first_value(text_all, pattern)
        if value: facts[key] = value
    kpss_facts = _extract_kpss_facts(page, text_all)
    facts.update(kpss_facts)
    if kpss_facts.get("kpss_score_type"):
        facts["kpss"] = kpss_facts["kpss_score_type"]
    city_value = _extract_city(page)
    if city_value:
        facts["city"] = city_value
    else:
        facts.pop("city", None)
    vacancy = facts.get("vacancy_count")
    vacancy_count = None
    if vacancy:
        try: vacancy_count = int(re.sub(r"\D", "", vacancy))
        except ValueError: pass
    application_start = (
        _date_after_label(text_all, "Başlangıç")
        or _date_after_label(text_all, "Başvuru başlangıcı")
        or _date_after_label(text_all, "Başvuru başlangıç")
    )
    application_end = (
        _date_after_label(text_all, "Son başvuru")
        or _date_after_label(text_all, "Başvuru bitiş")
        or _date_after_label(text_all, "Başvuruların son günü")
        or _date_after_label(text_all, "Son gün")
        or _date_after_label(text_all, "Başvuru için son tarih")
    )
    position_values = []
    for section in sections:
        heading = _clean(section.get("title") or "")
        if re.search(r"pozisyon|kadro", heading, re.I):
            position_values.extend(section.get("content") or [])
        elif _is_position_title(heading):
            position_values.append(heading)
            position_values.extend(section.get("content") or [])
    position_section = {"content": position_values} if position_values else None
    positions = []
    if position_section:
        joined_positions = " ".join(position_values).casefold()
        has_filter_chips = "tümü" in joined_positions and re.search(r"\d+\s+pozisyon\b", joined_positions)
        for value in position_values:
            if has_filter_chips and (
                value.casefold() in {"tümü", "lisans", "ortaöğretim", "ön lisans"}
                or re.search(r"^\d+\s+pozisyon(?:\s*[·•|/]\s*\d+)?$", value, re.I)
            ):
                continue
            if len(value) <= 120 and _is_position_title(value) and not _is_ui_noise(value):
                positions.append(value)
        positions = list(dict.fromkeys(positions))
    position_details = _extract_position_table_details(page.table_rows)
    if not position_details:
        position_details = _extract_position_details(position_section)
    if position_details:
        positions = list(dict.fromkeys(item.get("position") for item in position_details if item.get("position")))
    position_rules = {}
    if position_details:
        position_rules["position_details"] = position_details
        position_score_types = list(dict.fromkeys(
            score for item in position_details for score in item.get("kpss_score_types", [])
        ))
        if position_score_types:
            position_rules["kpss_score_types"] = position_score_types
        position_scores = [item.get("kpss_min_score") for item in position_details if item.get("kpss_min_score") not in (None, "")]
        if position_scores:
            position_rules["kpss_min_score"] = position_scores[0] if len(position_details) == 1 else "Kadroya göre"
    official_links = []
    application_links = []
    for link in links:
        host = (urlparse(link["url"]).hostname or "").lower()
        label = link.get("label") or ""
        external = bool(host and host not in HOSTS)
        official = external and (
            host.endswith((".gov.tr", ".bel.tr", ".edu.tr", ".k12.tr"))
            or re.search(r"resm[iî]|duyuru|kurum ilanı", label, re.I)
        )
        if official:
            official_links.append(link)
        # Never infer the application destination from a familiar platform host.
        # Accept only links whose own visible label explicitly identifies an
        # application action; unrelated links to Kariyer Kapısı/e-Devlet must not
        # become the apply URL merely because of their hostname.
        application = external and bool(re.search(
            r"başvur(?:u|uya|ular)?(?:\s+(?:yap|et|için| bağlantısı))?|basvur(?:u|uya|ular)?(?:\s+(?:yap|et|icin|baglantisi))?|apply\s+now|başvuru\s+ekranı|basvuru\s+ekrani",
            label, re.I
        ))
        if application:
            application_links.append(link)
    facts["application_start_date"] = application_start
    facts["application_end_date"] = application_end
    facts["vacancy_count"] = vacancy_count
    # Original KamuPusula editorial copy, composed only from verified source facts.
    # Source cards remain separately available as attributed detail.
    summary_parts = []
    recruitment = facts.get("recruitment_type")
    if vacancy_count and recruitment:
        summary_parts.append(f"{vacancy_count} kişilik {recruitment.lower()} personel alımı yapılacak.")
    elif vacancy_count:
        summary_parts.append(f"İlanda toplam {vacancy_count} kişilik kontenjan bulunuyor.")
    elif recruitment:
        summary_parts.append(f"Alım türü: {recruitment}.")
    else:
        summary_parts.append("İlan, kamu kurumundaki personel alımına ilişkin bilgileri içeriyor.")
    if positions:
        summary_parts.append("Alım yapılacak pozisyonlar: " + ", ".join(positions[:5]) + ".")
    if facts.get("city"): summary_parts.append(f"Görev yeri bilgisi: {facts['city']}.")
    if facts.get("kpss_score_type") or facts.get("kpss_min_score") or facts.get("kpss_year"):
        kpss_parts = []
        if facts.get("kpss_score_type"): kpss_parts.append(f"{facts['kpss_score_type']} puan türü")
        if facts.get("kpss_min_score"): kpss_parts.append(f"en az {facts['kpss_min_score']} puan")
        if facts.get("kpss_year"): kpss_parts.append(f"{facts['kpss_year']} KPSS")
        summary_parts.append("KPSS şartı: " + ", ".join(kpss_parts) + ".")
    elif facts.get("kpss"):
        summary_parts.append(f"Kaynak ilanda KPSS koşulu bulunuyor: {facts['kpss']}. Puan türü veya alt sınır açıkça ayrıştırılamadı.")
    if application_start and application_end:
        summary_parts.append(f"Başvurular {application_start} – {application_end} tarihleri arasında yapılacak.")
    elif application_end:
        summary_parts.append(f"Başvuru için son tarih {application_end} olarak belirtilmiş.")
    elif application_start:
        summary_parts.append(f"Başvuru başlangıcı {application_start}; son tarih kaynak sayfada doğrulanamadı.")
    else:
        summary_parts.append("Başvuru tarihleri kaynak sayfadan doğrulanamadı. Güncel takvim için kurumun resmî duyurusunu kontrol edin.")
    summary_parts.append("Başvurmadan önce ilgili kadronun öğrenim düzeyi, bölüm ve özel şartlarını inceleyin. Bağlayıcı bilgiler kurumun resmî duyurusunda yer alır.")
    editorial_summary = " ".join(summary_parts)
    candidate_checklist = []
    if positions:
        candidate_checklist.append("Başvuracağınız pozisyonun unvanını, kontenjanını ve o pozisyona özel şartları ayrı ayrı kontrol edin.")
    if facts.get("kpss"):
        candidate_checklist.append("KPSS puan türü, puan yılı ve varsa taban puan şartının başvuracağınız kadroyla eşleştiğini doğrulayın.")
    if application_start or application_end:
        candidate_checklist.append("Başvuru takvimini kontrol edin; sistemde başvuruyu son gün ve saatten önce tamamlayın.")
    if application_links:
        candidate_checklist.append("Başvuru portalındaki form ve belge yükleme adımlarını son onaydan önce gözden geçirin.")
    if not vacancy_count:
        candidate_checklist.append("Toplam kontenjan bilgisi bu sayfada net ayrıştırılamadı; kurum duyurusundan teyit edin.")
    if not application_end:
        candidate_checklist.append("Son başvuru tarihi otomatik olarak doğrulanamadı; başvuru yapmadan önce kurum duyurusunu kontrol edin.")
    details = {
        "schema_version": 1,
        "source": SOURCE_NAME,
        "source_page_url": url,
        "fetched_at": checked_at(),
        "intro": intro or None,
        "facts": {key: value for key, value in facts.items() if value not in (None, "", [], {})},
        "positions": positions,
        "sections": sections,
        "candidate_checklist": candidate_checklist,
        "application_links": application_links,
        "official_links": official_links,
        "pdf_cards_excluded": True,
        "editorial_summary": editorial_summary,
        "content_note": "Bilgiler herkese açık ilan sayfasından derlenmiş, KamuPusula tarafından yapılandırılmıştır. Resmî duyuru esas alınmalıdır.",
    }
    institution = None
    # Prefer a linked organization name; never mistake navigation or role
    # category links for the recruiting institution.
    organization_pattern = r"üniversite|bakanlık|belediye|müdür|başkanlık|ajans|enstitü|emniyet|jandarma|kurum|işletme|mahkeme|kurul|valilik|tübitak|kosgeb|tcdd|temsan|ösym|işkur"
    for link in links:
        host = (urlparse(link["url"]).hostname or "").lower()
        label = _clean(link.get("label") or "")
        if host in HOSTS and label and re.search(organization_pattern, label, re.I):
            if not re.search(r"ilan|pozisyon|başvur|personel|memur|kamu|al[ıi]m|işçi|kariyer|haberler|sınavlar|hesaplama|rehberler|memurjet", label, re.I):
                institution = label
                break
    if not institution:
        institution = _first_value(text_all, r"(?:Kurum|İlan sahibi)\s*[:：]?\s*([^|]{3,120})")
    if not institution:
        title_institution = re.match(r"^(.+?)\s+\d[\d.]*\s+(?=(?:sözleşmeli|kadrolu|personel|memur|işçi|uzman|öğretim|araştırmacı|mühendis|zabıta))", _clean(title), re.I)
        if title_institution:
            institution = title_institution.group(1).strip()
    institution = institution or "Kurum bilgisi ilan detayında doğrulanacak"
    deadline = application_end
    if not deadline:
        deadline = _date(_first_value(text_all, r"Son (?:başvuru|gün)\s+([^|]{4,50})") or "")
    recruitment_type = facts.get("recruitment_type")
    if not recruitment_type:
        recruitment_type = _first_value(text_all, r"(4/B\s*Sözleşmeli|Kadrolu memur|Sürekli işçi|Geçici işçi|Akademik personel)")
    city = facts.get("city")
    # Preserve the entire non-PDF card set as structured JSON; plain text remains
    # available for search and accessibility.
    description = editorial_summary
    return {
        "title": _clean(title)[:240],
        "institution": institution[:180],
        "description": description[:80000],
        "ai_readable_content": editorial_summary,
        "source_url": url,
        "source_name": SOURCE_NAME,
        "last_checked_at": checked_at(),
        "deadline": deadline,
        "application_start_date": application_start,
        "application_end_date": application_end,
        "positions": list(dict.fromkeys(positions))[:100],
        "eligibility_rules": position_rules,
        "city": city,
        "recruitment_type": recruitment_type,
        "vacancy_count": vacancy_count,
        "application_method": application_links[0]["url"] if application_links else None,
        "pdf_url": None,
        "source_details": details,
    }


def fetch_memurjet_announcements(progress_callback=None):
    """Fetch all currently open listing pages and their public detail pages."""
    global _LAST_STATUS
    checked = checked_at()
    errors, candidates, seen_urls = [], [], set()
    page_url = BASE_URL
    page_number = 1
    pages_checked = 0
    expected_total = None
    visited_pages = set()
    while page_number <= MAX_PAGES and len(candidates) < MAX_LISTINGS:
        if page_url in visited_pages:
            errors.append(f"Liste sayfası döngüsü algılandı: {page_url}")
            break
        visited_pages.add(page_url)
        try:
            links, next_page_url, total, has_more, controls = _list_page(page_url)
        except Exception as exc:
            errors.append(f"Liste sayfası {page_number}: {type(exc).__name__}: {str(exc)[:240]}")
            break
        pages_checked += 1
        if total is not None:
            expected_total = total
        fresh = [(url, title) for url, title in links if url not in seen_urls]
        if not fresh:
            if has_more and (expected_total is None or len(seen_urls) < expected_total):
                errors.append(f"Liste sayfası {page_number}: 'Daha fazla ilan göster' kontrolü bulundu ancak herkese açık sonraki sayfa bağlantısı bulunamadı. Kontrol ayrıntıları: {controls[:5]}")
            break
        for url, title in fresh:
            seen_urls.add(url)
            try:
                candidates.append(_detail(url, title))
            except Exception as exc:
                errors.append(f"{title[:100]}: {type(exc).__name__}: {str(exc)[:220]}")
            if progress_callback:
                try:
                    progress_callback({"stage":"details","progress":min(90, int(10 + 80 * len(seen_urls) / max(1, expected_total or len(seen_urls) + 10))),
                                       "completed":len(seen_urls),"total":expected_total or 0,"found":len(candidates)})
                except Exception:
                    pass
            time.sleep(0.5)
        if not next_page_url:
            if has_more and (expected_total is None or len(seen_urls) < expected_total):
                errors.append(f"Liste sayfası {page_number}: 'Daha fazla ilan göster' kontrolü bulundu ancak herkese açık sonraki sayfa bağlantısı bulunamadı. Kontrol ayrıntıları: {controls[:5]}")
            break
        page_url = next_page_url
        page_number += 1
        time.sleep(0.4)
    if expected_total is not None and len(seen_urls) < expected_total and not any("daha fazla ilan" in error for error in errors):
        errors.append(f"Kaynak {expected_total} açık ilan bildiriyor; yalnızca {len(seen_urls)} ilan bağlantısı bulundu. Tarama eksik olabilir.")
    if not candidates and errors:
        _LAST_STATUS = {"status":"failed","checked_at":checked,"found":0,"pages_checked":pages_checked,"errors":errors[:30]}
        raise RuntimeError("MemurJet ilanları alınamadı: " + " | ".join(errors[:5]))
    _LAST_STATUS = {"status":"partial" if errors else "completed","checked_at":checked,
                    "found":len(candidates),"pages_checked":pages_checked,
                    "expected_total":expected_total,"errors":errors[:30]}
    if progress_callback:
        try:
            progress_callback({"stage":"details","progress":90,"completed":len(seen_urls),"total":expected_total or len(seen_urls),"found":len(candidates)})
        except Exception:
            pass
    return candidates

def source_status():
    return dict(_LAST_STATUS)
