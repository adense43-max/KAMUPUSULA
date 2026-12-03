"""Public ÖSYM KPSS central placement announcement collector.

Only reads the public ÖSYM announcements index. It accepts KPSS central
placement preference guides, preference-period announcements, and placement
results; unrelated ÖSYM notices are ignored.
"""
from datetime import datetime, timezone
from html.parser import HTMLParser
from urllib.parse import urljoin, urlparse
from urllib.request import Request, urlopen

INDEX_URL = "https://www.osym.gov.tr/Duyurular/Index"
ALLOWED_HOSTS = {"www.osym.gov.tr", "osym.gov.tr"}
CENTRAL_PLACEMENT_MARKERS = (
    "tercih", "merkezi yerleştirme", "merkezi yerlestirme",
    "yerleştirme sonuç", "yerlestirme sonuc",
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


def is_kpss_central_placement(title: str) -> bool:
    lowered = " ".join(title.casefold().split())
    return "kpss" in lowered and any(
        marker in lowered for marker in CENTRAL_PLACEMENT_MARKERS
    )


def parse_announcements(html: str, base_url: str = INDEX_URL) -> list[dict]:
    parser = _AnnouncementParser()
    parser.feed(html)
    found = []
    seen = set()
    for href, title in parser.links:
        if not href or not title or not is_kpss_central_placement(title):
            continue
        url = urljoin(base_url, href)
        parsed = urlparse(url)
        if parsed.scheme != "https" or parsed.hostname not in ALLOWED_HOSTS:
            continue
        if url in seen:
            continue
        seen.add(url)
        found.append({
            "title": title[:240],
            "institution": "Ölçme, Seçme ve Yerleştirme Merkezi (ÖSYM)",
            "description": (
                "KPSS merkezi yerleştirme tercih süreciyle ilgili ÖSYM duyurusu. "
                "Tercih kılavuzu, tercih tarihleri veya yerleştirme sonuçları "
                "yönetici tarafından resmî duyurudan doğrulanmalıdır."
            ),
            "source_url": url,
            "source_name": "ÖSYM – KPSS Merkezi Yerleştirme",
        })
    return found


def fetch_announcements(timeout: int = 15) -> list[dict]:
    """Read the public ÖSYM announcements index for central KPSS placement."""
    request = Request(
        INDEX_URL,
        headers={"User-Agent": "KamuPusula/0.3 (+public KPSS central placement monitoring)"},
    )
    with urlopen(request, timeout=timeout) as response:
        if response.status != 200:
            raise RuntimeError(f"ÖSYM kaynağı HTTP {response.status} döndürdü")
        if urlparse(response.geturl()).hostname not in ALLOWED_HOSTS:
            raise RuntimeError("ÖSYM isteği izin verilmeyen bir alana yönlendirildi")
        if "html" not in response.headers.get("Content-Type", "").lower():
            raise RuntimeError("ÖSYM kaynağından HTML olmayan içerik alındı")
        html = response.read(2_000_000).decode("utf-8", errors="replace")
    return parse_announcements(html, base_url=INDEX_URL)


def checked_at() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")
