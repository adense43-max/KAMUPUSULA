"""Public ÖSYM announcement collector.

Only reads the public announcement index on osym.gov.tr. It never logs in,
submits forms, bypasses controls, or publishes listings automatically.
"""
from datetime import datetime, timezone
from html.parser import HTMLParser
from urllib.parse import urljoin, urlparse
from urllib.request import Request, urlopen

INDEX_URLS = (
    "https://www.osym.gov.tr/Duyurular/Index",
    "https://www.osym.gov.tr/BasinDuyuru/Index",
)
INDEX_URL = INDEX_URLS[0]
ALLOWED_HOST = "www.osym.gov.tr"
RECRUITMENT_TERMS = (
    "personel alımı", "personel alimi", "sözleşmeli personel",
    "sozlesmeli personel", "işçi alımı", "isci alimi", "memur alımı",
    "memur alimi", "uzman yardımcısı alımı", "uzman yardimcisi alimi",
    "bilişim personeli alımı", "bilisim personeli alimi",
    "kamu personeli alımı", "kamu personeli alimi",
    "personel giriş sınavı", "personeli giriş sınavı",
    "sözleşmeli bilişim personeli", "sozlesmeli bilisim personeli",
    "uzman yardımcılığı", "uzman yardimciligi",
    "uzman yardımcısı", "uzman yardimcisi",
    "alım ilanı", "alim ilani",
)


class _AnnouncementParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.links = []
        self._href = None
        self._parts = []

    def handle_starttag(self, tag, attrs):
        if tag.lower() == "a":
            self._href = dict(attrs).get("href")
            self._parts = []

    def handle_data(self, data):
        if self._href is not None:
            self._parts.append(data)

    def handle_endtag(self, tag):
        if tag.lower() == "a" and self._href is not None:
            title = " ".join(" ".join(self._parts).split())
            self.links.append((self._href, title))
            self._href = None
            self._parts = []


def parse_announcements(html: str, base_url: str = INDEX_URL) -> list[dict]:
    parser = _AnnouncementParser()
    parser.feed(html)
    found = []
    seen = set()
    for href, title in parser.links:
        if not href or not title:
            continue
        lowered = title.casefold()
        if not any(term in lowered for term in RECRUITMENT_TERMS):
            continue
        url = urljoin(base_url, href)
        parsed = urlparse(url)
        if parsed.scheme != "https" or parsed.hostname not in {ALLOWED_HOST, "osym.gov.tr"}:
            continue
        if url in seen:
            continue
        seen.add(url)
        found.append({
            "title": title[:240],
            "institution": "Ölçme, Seçme ve Yerleştirme Merkezi (ÖSYM)",
            "description": (
                "ÖSYM'nin resmî duyuru sayfasında personel alımıyla ilişkili "
                "olabilecek bir duyuru tespit edildi. İlan ayrıntıları ve şartları "
                "yönetici tarafından resmî kaynakta doğrulanmalıdır."
            ),
            "source_url": url,
            "source_name": "ÖSYM",
        })
    return found


def fetch_announcements(timeout: int = 15) -> list[dict]:
    """Read the public ÖSYM announcement indexes and merge candidates."""
    merged: dict[str, dict] = {}
    for index_url in INDEX_URLS:
        request = Request(
            index_url,
            headers={"User-Agent": "KamuPusula/0.1 (+public announcement monitoring)"},
        )
        with urlopen(request, timeout=timeout) as response:
            if response.status != 200:
                raise RuntimeError(f"ÖSYM kaynağı HTTP {response.status} döndürdü")
            if urlparse(response.geturl()).hostname not in {ALLOWED_HOST, "osym.gov.tr"}:
                raise RuntimeError("ÖSYM isteği izin verilmeyen bir alana yönlendirildi")
            content_type = response.headers.get("Content-Type", "")
            if "html" not in content_type.lower():
                raise RuntimeError("ÖSYM kaynağından HTML olmayan içerik alındı")
            html = response.read(2_000_000).decode("utf-8", errors="replace")
        for item in parse_announcements(html, base_url=index_url):
            merged[item["source_url"]] = item
    return list(merged.values())


def checked_at() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")
