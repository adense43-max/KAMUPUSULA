"""Public, server-side SBB Kamu İlan collector (no browser session required)."""
from __future__ import annotations
import re
from html.parser import HTMLParser
from urllib.parse import urljoin, urlparse
import requests
from pypdf import PdfReader
from io import BytesIO

ROOT = "https://kamuilan.sbb.gov.tr/"
HOST = "kamuilan.sbb.gov.tr"
TIMEOUT = 35
MAX_PAGES = 35
MAX_NOTICES = 1000
HEADERS = {"User-Agent": "KamuPusula/1.0 (+public recruitment notice indexing)", "Accept": "text/html,application/xhtml+xml,application/pdf,*/*"}

class PageParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.links=[]; self.inputs={}; self.text=[]; self._skip=0
    def handle_starttag(self, tag, attrs):
        a=dict(attrs)
        if tag in ("script","style","noscript"): self._skip += 1
        if tag=="a" and a.get("href"): self.links.append((a["href"], a.get("onclick",""), a.get("title","")))
        if tag=="input" and a.get("name"): self.inputs[a["name"]]=a.get("value","")
        if tag=="textarea" and a.get("name"): self.inputs[a["name"]]=""
    def handle_endtag(self, tag):
        if tag in ("script","style","noscript") and self._skip: self._skip -= 1
    def handle_data(self, data):
        if not self._skip and data.strip(): self.text.append(data.strip())

def _safe(url):
    u=urlparse(url)
    return u.scheme=="https" and u.hostname==HOST

def _page(session, url, data=None):
    r=session.post(url,data=data,headers=HEADERS,timeout=TIMEOUT) if data is not None else session.get(url,headers=HEADERS,timeout=TIMEOUT)
    r.raise_for_status()
    if not _safe(r.url): raise ValueError("SBB dışı yönlendirme engellendi")
    return r.text

def _detail_links(parser, base):
    out=[]
    for href, onclick, title in parser.links:
        url=urljoin(base,href)
        if _safe(url) and "ilandetay.aspx" in url.lower() and re.search(r"[?&]kod=",url,re.I):
            out.append({"url":url,"title":title})
    return out

def scan_sbb_public():
    session=requests.Session()
    session.headers.update(HEADERS)
    queue=[(ROOT,None)]
    seen=set(); notices={}
    failures=[]
    while queue and len(seen)<MAX_PAGES and len(notices)<MAX_NOTICES:
        url, postdata=queue.pop(0)
        key=url+"|"+str((postdata or {}).get("__EVENTARGUMENT",""))
        if key in seen: continue
        seen.add(key)
        try:
            raw=_page(session,url,postdata)
            p=PageParser(); p.feed(raw)
            for item in _detail_links(p,url): notices.setdefault(item["url"],item)
            for href,onclick,_ in p.links:
                match=re.search(r"__doPostBack\(['\"]([^'\"]+)['\"],\s*['\"](Page\$\d+)['\"]\)",(href or "")+" "+(onclick or ""),re.I)
                if match:
                    data=dict(p.inputs); data["__EVENTTARGET"]=match.group(1); data["__EVENTARGUMENT"]=match.group(2)
                    nxt=(url,data)
                    if url+"|"+match.group(2) not in seen and len(seen)+len(queue)<MAX_PAGES: queue.append(nxt)
                elif re.search(r"sonraki|ileri|next|›|»",href or "",re.I):
                    nxt=urljoin(url,href)
                    if _safe(nxt) and nxt+"|" not in seen: queue.append((nxt,None))
        except Exception as exc:
            failures.append(f"Liste sayfası: {type(exc).__name__}: {str(exc)[:160]}")
    records=[]
    for item in list(notices.values()):
        try:
            html=_page(session,item["url"])
            p=PageParser(); p.feed(html)
            body="\n".join(p.text)
            title=item["title"] or next((x for x in p.text if len(x)>8), "")
            pdf_url=None; pdf_text=""
            for href,_,label in p.links:
                candidate=urljoin(item["url"],href)
                if _safe(candidate) and (".pdf" in candidate.lower() or "pdf" in (label or "").lower()):
                    pdf_url=candidate; break
            if pdf_url:
                try:
                    response=session.get(pdf_url,headers=HEADERS,timeout=TIMEOUT)
                    response.raise_for_status()
                    if _safe(response.url) and len(response.content)<=18*1024*1024:
                        reader=PdfReader(BytesIO(response.content))
                        pdf_text="\n".join((page.extract_text() or "") for page in reader.pages[:80])[:60000]
                except Exception as exc:
                    failures.append(f"PDF okunamadı: {type(exc).__name__}: {str(exc)[:100]}")
            inst=re.search(r"(?:Kurum Adı|İlan Sahibi|Kurum|İdare)\s*[:：-]\s*([^\n]+)",body,re.I)
            records.append({"title":title,"institution":inst.group(1).strip() if inst else "",
                "source_url":item["url"],"text":body[:30000],"pdf_url":pdf_url,"pdf_text":pdf_text})
        except Exception as exc:
            failures.append(f"İlan ayrıntısı: {type(exc).__name__}: {str(exc)[:160]}")
    if not notices and failures: raise RuntimeError("; ".join(failures[:3]))
    return {"records":records,"found":len(notices),"pages":len(seen),"failed":len(failures),"errors":failures[:20]}
