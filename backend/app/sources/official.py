"""Additional official public-source adapters.

Only public HTML pages are read. Sources that require e-Devlet/session access are
listed for transparency but are not scraped or bypassed.
"""
import re
from datetime import datetime, timezone
from html.parser import HTMLParser
from urllib.parse import urljoin, urlparse
from urllib.request import Request, urlopen

from .osym import fetch_announcements as fetch_osym

USER_AGENT = "KamuPusula/0.2 (+public official notice monitoring)"
TERMS = (
    "personel alım", "personel alim", "sözleşmeli personel", "sozlesmeli personel",
    "işçi alım", "isci alim", "memur alım", "memur alim", "öğretim üyesi alım",
    "ogretim uyesi alim", "öğretim elemanı alım", "ogretim elemani alim",
    "uzman yardımcılığı", "uzman yardimciligi", "kariyer kapısı kamu işe alım",
)
_LAST_STATUS = {}

SOURCES = {
    "OSYM": {"name": "ÖSYM", "url": "https://www.osym.gov.tr/Duyurular/Index", "mode": "active"},
    "RESMI_GAZETE": {"name": "Resmî Gazete", "url": "https://www.resmigazete.gov.tr/", "mode": "active"},
    "SBB_KAMU_ILAN": {"name": "SBB Kamu İlan Portalı", "url": "https://kamuilan.sbb.gov.tr/", "mode": "active"},
    "ILAN_GOV": {"name": "ilan.gov.tr (Basın İlan Kurumu)", "url": "https://www.ilan.gov.tr/ilan/tum-ilanlar/personel-alimi?ats=5", "mode": "active"},
    "KARIYER_KAPISI": {"name": "Kariyer Kapısı", "url": "https://kariyerkapisi.gov.tr/isealim", "mode": "public_page_review"},
    "ISKUR": {"name": "İŞKUR", "url": "https://www.iskur.gov.tr/", "mode": "public_page_review"},
}

class _Links(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.links=[]; self.href=None; self.parts=[]
    def handle_starttag(self, tag, attrs):
        if tag.lower()=="a":
            self.href=dict(attrs).get("href"); self.parts=[]
    def handle_data(self, data):
        if self.href is not None: self.parts.append(data)
    def handle_endtag(self, tag):
        if tag.lower()=="a" and self.href is not None:
            self.links.append((self.href, " ".join(" ".join(self.parts).split())))
            self.href=None; self.parts=[]

class _Blocks(HTMLParser):
    BLOCKS={"p","h1","h2","h3","h4","strong","b","li","td"}
    def __init__(self):
        super().__init__(convert_charrefs=True); self.blocks=[]; self.tag=None; self.parts=[]
    def handle_starttag(self, tag, attrs):
        if tag.lower() in self.BLOCKS:
            self._finish(); self.tag=tag.lower(); self.parts=[]
    def handle_data(self, data):
        if self.tag: self.parts.append(data)
    def handle_endtag(self, tag):
        if self.tag==tag.lower(): self._finish()
    def _finish(self):
        value=" ".join(" ".join(self.parts).split())
        if value: self.blocks.append(value)
        self.tag=None; self.parts=[]

def _get(url, timeout=15, limit=2_000_000):
    parsed=urlparse(url)
    if parsed.scheme!="https": raise ValueError("Yalnızca HTTPS kaynakları okunabilir")
    request=Request(url, headers={"User-Agent":USER_AGENT})
    with urlopen(request, timeout=timeout) as response:
        final=urlparse(response.geturl())
        if response.status!=200 or final.scheme!="https" or final.hostname!=parsed.hostname:
            raise RuntimeError("Kaynak yönlendirmesi veya HTTP yanıtı doğrulanamadı")
        if "html" not in response.headers.get("Content-Type","").lower():
            raise RuntimeError("Kaynak HTML değil")
        return response.read(limit).decode("utf-8", errors="replace")

def _is_recruitment(text):
    value=text.casefold()
    return any(term in value for term in TERMS)

def _resmi_gazete():
    root="https://www.resmigazete.gov.tr/"
    html=_get(root)
    parser=_Links(); parser.feed(html)
    pages=[]
    for href,label in parser.links:
        url=urljoin(root,href)
        parsed=urlparse(url)
        if parsed.hostname not in {"www.resmigazete.gov.tr","resmigazete.gov.tr"}: continue
        if re.search(r"/ilanlar/eskiilanlar/\d{4}/\d{8}-4\.htm$", parsed.path):
            pages.append(url)
    results=[]
    for page in dict.fromkeys(pages[:2]):
        page_html=_get(page)
        blocks=_Blocks(); blocks.feed(page_html)
        institution="Resmî Gazete – çeşitli kurumlar"
        for index, block in enumerate(blocks.blocks):
            if re.search(r"(Rektörlüğünden|Başkanlığından|Genel Müdürlüğünden|Bakanlığından|Belediye Başkanlığından):?$", block, re.I):
                institution=block.rstrip(":")
            if _is_recruitment(block) and len(block)>12:
                results.append({
                    "title": block[:240],
                    "institution": institution[:180],
                    "description": "Resmî Gazete'nin Çeşitli İlanlar bölümünde personel alımıyla ilişkili olabilecek metin tespit edildi. İlanın tamamı, başvuru şartları ve tarihleri yönetici tarafından resmî metinden doğrulanmalıdır.",
                    "source_url": page,
                    "source_name": "Resmî Gazete",
                })
    return results

def _record_status(key, ok, count=0, error=None):
    _LAST_STATUS[key] = {
        "last_checked_at": checked_at(),
        "last_result": "success" if ok else "error",
        "candidates_found": int(count),
        "error": (str(error)[:300] if error else None),
    }


def fetch_all_announcements():
    """Fetch public indexes independently and retain per-source diagnostics."""
    rows = []
    try:
        found = fetch_osym()
        rows.extend(found)
        _record_status("OSYM", True, len(found))
    except Exception as exc:
        _record_status("OSYM", False, error=exc)

    try:
        found = _resmi_gazete()
        rows.extend(found)
        _record_status("RESMI_GAZETE", True, len(found))
    except Exception as exc:
        _record_status("RESMI_GAZETE", False, error=exc)

    # Kariyer Kapısı: only links visible in its public HTML are considered.
    try:
        html = _get(SOURCES["KARIYER_KAPISI"]["url"])
        parser = _Links()
        parser.feed(html)
        found = []
        for href, label in parser.links:
            if not _is_recruitment(label):
                continue
            url = urljoin(SOURCES["KARIYER_KAPISI"]["url"], href)
            parsed = urlparse(url)
            if parsed.scheme == "https" and parsed.hostname in {"kariyerkapisi.gov.tr", "www.kariyerkapisi.gov.tr"}:
                found.append({
                    "title": label[:240],
                    "institution": "Kariyer Kapısı üzerinden ilan veren kamu kurumu",
                    "description": "Kariyer Kapısı'nın herkese açık sayfasında ilanla ilişkili bağlantı tespit edildi. Kurum, şartlar ve son başvuru tarihi yönetici tarafından doğrulanmalıdır.",
                    "source_url": url,
                    "source_name": "Kariyer Kapısı",
                })
        rows.extend(found)
        if found:
            _record_status("KARIYER_KAPISI", True, len(found))
        else:
            # A successful HTML response with no matching anchor does not prove
            # that the dynamically rendered portal has no active announcements.
            _LAST_STATUS["KARIYER_KAPISI"] = {
                "last_checked_at": checked_at(),
                "last_result": "partial",
                "candidates_found": 0,
                "error": "Sayfaya erişildi ancak ilan listesi herkese açık HTML bağlantılarında bulunamadı; dinamik ilan verisi bu taramada doğrulanamadı.",
            }
    except Exception as exc:
        _record_status("KARIYER_KAPISI", False, error=exc)

    # Public central portals: collect only links explicitly exposed in public HTML.
    for key in ("SBB_KAMU_ILAN", "ILAN_GOV"):
        source_url = SOURCES[key]["url"]
        try:
            html = _get(source_url)
            parser = _Links()
            parser.feed(html)
            host = urlparse(source_url).hostname
            found = []
            for href, label in parser.links:
                url = urljoin(source_url, href)
                parsed = urlparse(url)
                if parsed.scheme != "https" or parsed.hostname != host:
                    continue
                if key == "ILAN_GOV":
                    # This URL is already scoped to the Personel Alımı category.
                    # Accept only individual announcement detail links, not
                    # unrelated navigation links or other portal categories.
                    if not parsed.path.startswith("/ilan/kurum-ilanlari") or not parsed.query:
                        continue
                    title = label.strip() or "ilan.gov.tr personel alımı ilanı"
                else:
                    if not _is_recruitment(label):
                        continue
                    title = label.strip()
                if not title:
                    continue
                found.append({
                    "title": title[:240],
                    "institution": SOURCES[key]["name"],
                    "description": "ilan.gov.tr Personel Alımı kategorisindeki herkese açık ilan bağlantısı. Kurum, pozisyon, şartlar ve başvuru tarihleri yönetici tarafından ilan detayından doğrulanmalıdır.",
                    "source_url": url,
                    "source_name": SOURCES[key]["name"],
                })
            rows.extend(found)
            _record_status(key, True, len(found))
        except Exception as exc:
            _record_status(key, False, error=exc)

    # İŞKUR e-Şube has authenticated/search and security-control flows.
    # We do not automate those flows or bypass access controls.
    _LAST_STATUS["ISKUR"] = {"last_checked_at": checked_at(), "last_result": "not_implemented", "candidates_found": 0, "error": "Güvenlik kontrolü/oturum gerektiren ilan araması otomatikleştirilmedi"}

    unique = {}
    for row in rows:
        unique[(row["source_url"], row["title"].casefold())] = row
    return list(unique.values())


def source_status():
    result = []
    for key, item in SOURCES.items():
        last = _LAST_STATUS.get(key, {})
        if key == "ISKUR":
            mode = "Oturum/güvenlik kontrolü nedeniyle otomatik aktarım kapalı"
        elif key == "KARIYER_KAPISI":
            mode = "HTML bağlantıları kontrol edilir; aktif ilan listesi dinamik yüklendiği için kapsam sınırlı olabilir"
        elif key in {"SBB_KAMU_ILAN", "ILAN_GOV"}:
            mode = "Herkese açık HTML bağlantıları taranır; dinamik içerik görünmeyebilir"
        else:
            mode = "Herkese açık duyuru sayfası taranır"
        result.append({
            "key": key, "name": item["name"], "url": item["url"],
            "mode": mode,
            "last_checked_at": last.get("last_checked_at"),
            "last_result": last.get("last_result", "not_checked"),
            "candidates_found": last.get("candidates_found", 0),
            "error": last.get("error"),
        })
    return result

def checked_at():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")
