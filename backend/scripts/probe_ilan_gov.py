"""Non-invasive connectivity probe for the public ilan.gov.tr endpoints."""
import json
from http.cookiejar import CookieJar
from urllib.error import HTTPError, URLError
from urllib.parse import urlparse
from urllib.request import Request, build_opener, HTTPCookieProcessor

BASE = "https://www.ilan.gov.tr"
CATEGORY = BASE + "/ilan/tum-ilanlar/personel-alimi?currentPage=1&order=desc&field=publish_time&ats=5"
SITEMAPS = [BASE + "/sitemap/ads.xml", BASE + "/sitemap/daily-ads.xml"]
API = BASE + "/api/api/services/app/Ad/AdsByFilter"
UA = "KamuPusula/0.4 (+public ilan.gov.tr personnel notice monitoring)"
opener = build_opener(HTTPCookieProcessor(CookieJar()))


def probe(label, request, xml=False):
    try:
        with opener.open(request, timeout=25) as response:
            data = response.read(1200)
            print(json.dumps({
                "target": label, "status": response.status,
                "content_type": response.headers.get("Content-Type"),
                "bytes_sampled": len(data),
                "xml_root": next((tag for tag in (b"<urlset", b"<sitemapindex") if tag in data), None).decode() if xml and any(tag in data for tag in (b"<urlset", b"<sitemapindex")) else None,
            }, ensure_ascii=False))
            return response.status
    except HTTPError as exc:
        print(json.dumps({"target": label, "status": exc.code, "reason": exc.reason,
                          "body": exc.read(300).decode("utf-8", "replace")}, ensure_ascii=False))
    except (URLError, TimeoutError, OSError) as exc:
        print(json.dumps({"target": label, "error": f"{type(exc).__name__}: {exc}"}, ensure_ascii=False))
    return None


probe("robots", Request(BASE + "/robots.txt", headers={"User-Agent": UA, "Accept": "text/plain"}))
probe("personnel_category", Request(CATEGORY, headers={"User-Agent": UA, "Accept": "text/html"}))
for url in SITEMAPS:
    probe(url.rsplit("/", 1)[-1], Request(url, headers={"User-Agent": UA, "Accept": "application/xml,text/xml,*/*"}), xml=True)

body = json.dumps({
    "keys": {"txv": [73], "currentPage": [1]},
    "sorting": "publish_time desc",
    "skipCount": 0,
    "maxResultCount": 50,
}).encode()
probe("ads_by_filter_api", Request(API, data=body, headers={
    "User-Agent": UA,
    "Accept": "application/json, text/plain, */*",
    "Accept-Language": "tr-TR,tr;q=0.9,en;q=0.8",
    "Origin": BASE,
    "Referer": CATEGORY,
    "Content-Type": "application/json",
}, method="POST"))
