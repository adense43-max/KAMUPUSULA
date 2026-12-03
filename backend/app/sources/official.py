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
SOURCES = {
    "OSYM": {"name": "ÖSYM", "url": "https://www.osym.gov.tr/Duyurular/Index", "mode": "active"},
    "RESMI_GAZETE": {"name": "Resmî Gazete", "url": "https://www.resmigazete.gov.tr/", "mode": "active"},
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

def fetch_all_announcements():
    """Fetch supported public indexes. Never logs into e-Devlet or bypasses controls."""
    rows=[]
    rows.extend(fetch_osym())
    try:
        rows.extend(_resmi_gazete())
    except Exception:
        # A single unavailable source must not block the other source adapters.
        pass
    # Kariyer Kapısı is a public dynamic portal; inspect only its public HTML.
    # It may render records client-side, so no candidates are fabricated when
    # the public HTML does not expose announcement links.
    try:
        html=_get(SOURCES["KARIYER_KAPISI"]["url"])
        parser=_Links(); parser.feed(html)
        for href,label in parser.links:
            if not _is_recruitment(label): continue
            url=urljoin(SOURCES["KARIYER_KAPISI"]["url"],href)
            parsed=urlparse(url)
            if parsed.scheme=="https" and parsed.hostname in {"kariyerkapisi.gov.tr","www.kariyerkapisi.gov.tr"}:
                rows.append({
                    "title": label[:240], "institution":"Kariyer Kapısı üzerinden ilan veren kamu kurumu",
                    "description":"Kariyer Kapısı'nın herkese açık sayfasında ilanla ilişkili bağlantı tespit edildi. Kurum, şartlar ve son başvuru tarihi yönetici tarafından doğrulanmalıdır.",
                    "source_url":url, "source_name":"Kariyer Kapısı",
                })
    except Exception:
        pass
    unique={}
    for row in rows:
        unique[(row["source_url"], row["title"].casefold())]=row
    return list(unique.values())

def source_status():
    return [
        {"key":key,"name":item["name"],"url":item["url"],
         "status":"otomatik tarama" if item["mode"]=="active" else "açık sayfa kontrolü; ilan verisi oturum/dinamik yapı nedeniyle doğrulanmadı"}
        for key,item in SOURCES.items()
    ]

def checked_at():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")
