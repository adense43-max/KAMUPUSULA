"""Single-source ilan.gov.tr Personel Alımı collector.

Reads only the public Personel Alımı category, newest-first. Every discovered
notice is stored as pending; a human administrator must verify and approve it.
"""
import re
import json
from datetime import datetime, timezone
from html.parser import HTMLParser
from urllib.parse import urljoin, urlparse, urlencode
from urllib.request import Request, urlopen

BASE_URL = "https://www.ilan.gov.tr/ilan/tum-ilanlar/personel-alimi"
API_URL = "https://www.ilan.gov.tr/api/services/app/Ad/AdsByFilter"
API_FALLBACK_URLS = (API_URL, "https://www.ilan.gov.tr/api/api/services/app/Ad/AdsByFilter")
PAGE_SIZE = 50
MAX_TOTAL = 500
USER_AGENT = "KamuPusula/0.4 (+public ilan.gov.tr personnel notice monitoring)"
_LAST_STATUS = {}

SOURCES = {
    "ILAN_GOV": {
        "name": "ilan.gov.tr – Personel Alımı",
        "url": BASE_URL + "?currentPage=1&order=desc&field=publish_time&ats=5",
        "mode": "active",
    }
}


class _Links(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.links = []
        self.href = None
        self.parts = []

    def handle_starttag(self, tag, attrs):
        if tag.lower() == "a":
            self.href = dict(attrs).get("href")
            self.parts = []

    def handle_data(self, data):
        if self.href is not None:
            self.parts.append(data)

    def handle_endtag(self, tag):
        if tag.lower() == "a" and self.href is not None:
            self.links.append((self.href, " ".join(" ".join(self.parts).split())))
            self.href = None
            self.parts = []


class _PageText(HTMLParser):
    BLOCKS = {"title", "h1", "h2", "h3", "p", "li", "td", "th", "strong", "b"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.blocks = []
        self.tag = None
        self.parts = []

    def handle_starttag(self, tag, attrs):
        tag = tag.lower()
        if tag in self.BLOCKS:
            self._finish()
            self.tag = tag
            self.parts = []

    def handle_data(self, data):
        if self.tag:
            self.parts.append(data)

    def handle_endtag(self, tag):
        if self.tag == tag.lower():
            self._finish()

    def _finish(self):
        value = " ".join(" ".join(self.parts).split())
        if value:
            self.blocks.append((self.tag, value))
        self.tag = None
        self.parts = []


def page_url(page: int = 1) -> str:
    return BASE_URL + "?" + urlencode({
        "currentPage": page,
        "order": "desc",
        "field": "publish_time",
        "ats": "5",
    })


def _get(url: str, timeout: int = 18, limit: int = 2_500_000) -> str:
    parsed = urlparse(url)
    if parsed.scheme != "https" or parsed.hostname != "www.ilan.gov.tr":
        raise ValueError("Yalnızca ilan.gov.tr HTTPS sayfaları okunabilir")
    request = Request(url, headers={"User-Agent": USER_AGENT})
    with urlopen(request, timeout=timeout) as response:
        final = urlparse(response.geturl())
        if response.status != 200 or final.scheme != "https" or final.hostname != parsed.hostname:
            raise RuntimeError("ilan.gov.tr yanıtı veya yönlendirmesi doğrulanamadı")
        if "html" not in response.headers.get("Content-Type", "").lower():
            raise RuntimeError("ilan.gov.tr sayfası HTML değil")
        return response.read(limit).decode("utf-8", errors="replace")


def _is_detail_url(url: str) -> bool:
    parsed = urlparse(url)
    return (
        parsed.scheme == "https"
        and parsed.hostname == "www.ilan.gov.tr"
        and parsed.path.startswith("/ilan/kurum-ilanlari")
        and bool(parsed.query)
    )


def _institution_from(blocks: list[tuple[str, str]]) -> str:
    patterns = (
        r".{2,150}(?:Üniversitesi|Üniversite Rektörlüğü|Belediye Başkanlığı|"
        r"Genel Müdürlüğü|Bakanlığı|Başkanlığı|Kaymakamlığı|Valiliği|"
        r"İl Müdürlüğü|Müdürlüğü|Rektörlüğü)$"
    )
    values = [value.strip(" :-") for _, value in blocks]
    for index, candidate in enumerate(values):
        if re.search(r"^İlan Sahibi$", candidate, re.IGNORECASE) and index + 1 < len(values):
            owner = values[index + 1]
            if len(owner) >= 3 and owner.casefold() not in {"ilan sahibi", "personel alımı"}:
                return owner[:180]
    for candidate in values:
        if re.search(patterns, candidate, re.IGNORECASE):
            return candidate[:180]
    return "İlan sahibi kurum incelemede doğrulanacak"



def _read_public_pdf(url: str) -> str:
    parsed = urlparse(url)
    if parsed.scheme != "https" or parsed.hostname not in {"www.ilan.gov.tr", "ilan.gov.tr"}:
        return ""
    request = Request(url, headers={"User-Agent": USER_AGENT})
    with urlopen(request, timeout=25) as response:
        final = urlparse(response.geturl())
        if response.status != 200 or final.scheme != "https" or final.hostname != parsed.hostname:
            return ""
        data = response.read(12_000_000)
        content_type = response.headers.get("Content-Type", "").lower()
    if "pdf" not in content_type and not data.startswith(b"%PDF"):
        return ""
    from io import BytesIO
    from pypdf import PdfReader
    reader = PdfReader(BytesIO(data))
    return "\n".join((page.extract_text() or "") for page in reader.pages[:80])[:120_000]


def _extract_pdf_rules(text: str) -> dict:
    rules = {}
    types = sorted(set(re.findall(r"\bKPSS\s*(?:puan türü\s*)?[:：-]?\s*(P\d{1,3})\b", text, re.IGNORECASE)))
    if types:
        rules["kpss_score_types"] = [value.upper() for value in types]
    values = re.findall(r"(?:en az|asgari|minimum|taban)\s*(?:KPSS\s*)?(?:puanı?\s*)?[:：-]?\s*(\d{2}(?:[.,]\d{1,2})?)", text, re.IGNORECASE)
    valid = [float(value.replace(",", ".")) for value in values if 50 <= float(value.replace(",", ".")) <= 100]
    if valid:
        rules["kpss_min_score"] = max(valid)
    levels = []
    for label in ("Lise", "Ortaöğretim", "Ön lisans", "Önlisans", "Lisans"):
        if label.casefold() in text.casefold():
            levels.append(label)
    if levels:
        rules["education_levels"] = sorted(set(levels))
    return rules

def _detail_candidate(url: str, card_title: str) -> dict:
    title = card_title.strip() or "ilan.gov.tr personel alımı ilanı"
    institution = "İlan sahibi kurum incelemede doğrulanacak"
    description = (
        "ilan.gov.tr Personel Alımı kategorisinden otomatik tespit edildi. "
        "İlan sahibi, pozisyon, kontenjan, başvuru tarihleri ve şartlar yönetici "
        "tarafından resmî ilan metninden doğrulanmalıdır."
    )
    pdf_url = None
    eligibility_rules = {}
    try:
        html = _get(url)
        parser = _PageText()
        parser.feed(html)
        links = _Links()
        links.feed(html)
        for href, label in links.links:
            if href and (".pdf" in href.lower() or "pdf" in label.casefold() or "belgeyi indir" in label.casefold()):
                candidate = urljoin(url, href)
                parsed_pdf = urlparse(candidate)
                if parsed_pdf.scheme == "https" and parsed_pdf.hostname in {"www.ilan.gov.tr", "ilan.gov.tr"}:
                    pdf_url = candidate
                    break
        blocks = parser.blocks
        headings = [value for tag, value in blocks if tag in {"h1", "h2", "title"}]
        if headings:
            title = headings[0][:240]
        institution = _institution_from(blocks)
        excerpt = " ".join(value for _, value in blocks[:18])
        if excerpt:
            description = (excerpt[:1800] + " ") + (
                " | Otomatik önizleme; tüm bilgiler yönetici tarafından doğrulanmalıdır."
            )
        if pdf_url:
            try:
                eligibility_rules = _extract_pdf_rules(_read_public_pdf(pdf_url))
            except Exception:
                eligibility_rules = {}
    except Exception as exc:
        description += f" Detay sayfası bu taramada okunamadı ({type(exc).__name__}); bağlantı inceleme için saklandı."
    return {
        "title": title[:240],
        "institution": institution,
        "description": description[:10000],
        "source_url": url,
        "source_name": SOURCES["ILAN_GOV"]["name"],
        "pdf_url": pdf_url,
        "eligibility_rules": eligibility_rules,
    }


def _api_post(page: int) -> dict:
    body = {
        "keys": {"txv": [73], "currentPage": [page]},
        "sorting": "publish_time desc",
        "skipCount": (page - 1) * PAGE_SIZE,
        "maxResultCount": PAGE_SIZE,
    }
    errors = []
    for endpoint in API_FALLBACK_URLS:
        request = Request(
            endpoint,
            data=json.dumps(body).encode("utf-8"),
            headers={
                "User-Agent": "Mozilla/5.0 (compatible; KamuPusula/0.5; +https://github.com/adense43-max/KAMUPUSULA)",
                "Content-Type": "application/json",
                "Accept": "application/json, text/plain, */*",
                "Accept-Language": "tr-TR,tr;q=0.9,en;q=0.8",
                "Origin": "https://www.ilan.gov.tr",
                "Referer": page_url(page),
            },
            method="POST",
        )
        try:
            with urlopen(request, timeout=30) as response:
                status = getattr(response, "status", 200)
                if status != 200:
                    raise RuntimeError(f"HTTP {status}")
                raw = response.read(5_000_000)
            payload = json.loads(raw.decode("utf-8", errors="replace"))
            if not isinstance(payload, dict) or not isinstance(payload.get("result"), dict):
                raise RuntimeError("API yanıtında result nesnesi yok")
            result = payload["result"]
            # ABP tabanlı servisler genellikle items döndürür; bazı sürümler ads kullanır.
            rows = result.get("ads")
            if rows is None:
                rows = result.get("items")
            if rows is None:
                rows = result.get("data")
            if not isinstance(rows, list):
                raise RuntimeError(
                    "API ilan listesi alanı bulunamadı; result alanları: "
                    + ", ".join(sorted(str(key) for key in result.keys())[:20])
                )
            result["ads"] = rows
            return result
        except Exception as exc:
            from urllib.error import HTTPError
            if isinstance(exc, HTTPError):
                detail = f"HTTP {exc.code} {exc.reason}"
                try:
                    body_text = exc.read(500).decode("utf-8", errors="replace").strip()
                    if body_text:
                        detail += f" — {body_text[:300]}"
                except Exception:
                    pass
            else:
                detail = f"{type(exc).__name__}: {exc}"
            errors.append(f"{endpoint}: {detail}")
            # 403/429 are access/rate-limit responses; do not try alternate routes.
            if isinstance(exc, HTTPError) and exc.code in (403, 429):
                break
    raise RuntimeError("ilan.gov.tr API isteği başarısız. " + " | ".join(errors)[:1200])
