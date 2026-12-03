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
cookie_jar = CookieJar()\nopener = build_opener(HTTPCookieProcessor(cookie_jar))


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
cookies = list(cookie_jar)
print(json.dumps({"target": "category_cookies", "cookie_names": [cookie.name for cookie in cookies]}, ensure_ascii=False))


# Inspect the readable category HTML for server-rendered links and frontend bundles.
try:
    with opener.open(Request(CATEGORY, headers={"User-Agent": UA, "Accept": "text/html"}), timeout=25) as response:
        html = response.read(5_000_000).decode("utf-8", "replace")
    import re
    hrefs = re.findall(r"""href=["']([^"']+)["']""", html, re.IGNORECASE)
    scripts = re.findall(r"""<script[^>]+src=["']([^"']+)["']""", html, re.IGNORECASE)
    detail_links = [href for href in hrefs if "/ilan/" in href]
    title_match = re.search(r"<title[^>]*>(.*?)</title>", html, re.I | re.S)
    print(json.dumps({
        "target": "category_html_inspection",
        "html_bytes": len(html.encode("utf-8")),
        "title": title_match.group(1).strip()[:200] if title_match else None,
        "detail_link_count": len(detail_links),
        "detail_links_sample": detail_links[:12],
        "script_sources": scripts[:30],
        "contains_adsbyfilter": "AdsByFilter" in html,
        "contains_personnel_text": "Personel Alımı" in html or "Kamu-Akademik Personel" in html,
        "html_sample": html[:1800],
    }, ensure_ascii=False))
    # Inspect the public Angular bundles for the actual frontend API routes.
    from urllib.parse import urljoin
    for script_url in scripts:
        try:
            full_url = urljoin(BASE + "/", script_url)
            with opener.open(Request(full_url, headers={"User-Agent": UA}), timeout=30) as response:
                bundle = response.read(12_000_000).decode("utf-8", "replace")
            matches = []
            for pattern in (r"AdsByFilter", r"adsByFilter", r"/api/api/", r"services/app/Ad", r"apiUrl", r"baseUrl"):
                for match in list(re.finditer(pattern, bundle, re.I))[:8]:
                    matches.append(bundle[max(0, match.start()-180):min(len(bundle), match.end()+260)])
            if matches:
                print(json.dumps({
                    "target": "frontend_bundle",
                    "script": script_url,
                    "bytes": len(bundle),
                    "matches": matches[:20],
                }, ensure_ascii=False))
        except Exception as exc:
            print(json.dumps({"target": "frontend_bundle", "script": script_url,
                              "error": f"{type(exc).__name__}: {exc}"}))

except Exception as exc:
    print(json.dumps({"target": "category_html_inspection", "error": f"{type(exc).__name__}: {exc}"}))

for url in SITEMAPS:
    probe(url.rsplit("/", 1)[-1], Request(url, headers={"User-Agent": UA, "Accept": "application/xml,text/xml,*/*"}), xml=True)

# The Angular homepage uses separate read-only endpoints for latest/popular ads.
for endpoint in ("GetAdsByPublishTime", "GetPopularAdsOfToday", "GetAdStatsByAdType"):
    url = BASE + "/api/api/services/app/AdHomePage/" + endpoint
    probe("homepage_" + endpoint, Request(url, headers={
        "User-Agent": UA, "Accept": "text/plain", "Referer": CATEGORY,
        "Accept-Language": "tr-TR,tr;q=0.9,en;q=0.8",
    }))

body = json.dumps({
    "keys": {"txv": [73], "currentPage": [1]},
    "sorting": "publish_time desc",
    "skipCount": 0,
    "maxResultCount": 50,
}).encode()
api_headers = {
    "User-Agent": UA,
    "Accept": "text/plain",
    "Accept-Language": "tr-TR,tr;q=0.9,en;q=0.8",
    "Origin": BASE,
    "Referer": CATEGORY,
    "Content-Type": "application/json-patch+json",
}
from urllib.parse import unquote
xsrf = next((cookie.value for cookie in cookies if cookie.name.lower() == "xsrf-token"), None)
if xsrf:
    api_headers["X-XSRF-TOKEN"] = unquote(xsrf)
probe("ads_by_filter_api_angular_headers", Request(API, data=body, headers=api_headers, method="POST"))
