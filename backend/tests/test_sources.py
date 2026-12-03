import io
import json
from app.sources import official


def test_category_url_is_newest_first_and_starts_at_first_page():
    assert official.page_url(1) == (
        "https://www.ilan.gov.tr/ilan/tum-ilanlar/personel-alimi"
        "?currentPage=1&order=desc&field=publish_time&ats=5"
    )


def test_only_same_host_personnel_detail_links_are_accepted():
    html = """
    <a href="/ilan/kurum-ilanlari?adv=M057236">Kamu-Akademik Personel ilanı</a>
    <a href="/ilan/tum-ilanlar/ihale?ats=1">İhale duyuruları</a>
    <a href="https://evil.example/ilan/kurum-ilanlari?adv=ABC">Personel ilanı</a>
    <a href="http://www.ilan.gov.tr/ilan/kurum-ilanlari?adv=HTTP">HTTP ilan</a>
    """
    parser = official._Links()
    parser.feed(html)
    accepted = [
        official.urljoin(official.page_url(1), href)
        for href, _ in parser.links
        if href and official._is_detail_url(official.urljoin(official.page_url(1), href))
    ]
    assert accepted == ["https://www.ilan.gov.tr/ilan/kurum-ilanlari?adv=M057236"]
    assert official._is_detail_url("https://www.ilan.gov.tr/ilan/2290254/kamu-akademik-personel-personel-alimi")
    assert official._is_detail_url("https://www.ilan.gov.tr/ilan/2290254")
    assert not official._is_detail_url("https://evil.example/ilan/2290254")


def _ad(i):
    return {
        "id": i,
        "adNo": f"NO{i:06d}",
        "title": f"Personel alımı ilanı {i}",
        "addressCityName": "ANKARA",
        "advertiserName": "ÖRNEK ÜNİVERSİTESİ REKTÖRLÜĞÜ",
        "publishStartDate": "2026-12-03",
        "urlStr": f"/ilan/kurum-ilanlari?adv=M{i:06d}",
        "adSourceName": "Kamu-Akademik Personel",
        "adTypeFilters": [{"key": "KPSS", "value": "P3"}],
    }


def test_fetch_collects_all_pages_from_official_api_newest_first(monkeypatch):
    requested = []

    def fake_api(page):
        requested.append(page)
        start = (page - 1) * 50 + 1
        end = min(start + 50, 164)
        return {"totalCount": 163, "ads": [_ad(i) for i in range(start, end)]}

    monkeypatch.setattr(official, "_api_post", fake_api)
    rows = official.fetch_ilan_gov_announcements()

    assert len(rows) == 163
    assert requested == [1, 2, 3, 4]
    assert rows[0]["title"] == "Personel alımı ilanı 1"
    assert rows[-1]["title"] == "Personel alımı ilanı 163"
    assert rows[0]["institution"] == "ÖRNEK ÜNİVERSİTESİ REKTÖRLÜĞÜ"
    assert rows[0]["city"] == "ANKARA"
    assert rows[0]["source_name"] == "ilan.gov.tr – Personel Alımı"
    assert "NO000001" in rows[0]["description"]

    status = official.source_status()
    assert len(status) == 1
    assert status[0]["key"] == "ILAN_GOV"
    assert status[0]["last_result"] == "success"
    assert status[0]["candidates_found"] == 163
    assert status[0]["total_count"] == 163
    assert status[0]["sort"] == "publish_time_desc"


def test_empty_api_result_is_partial_not_success(monkeypatch):
    monkeypatch.setattr(official, "_api_post", lambda page: {"totalCount": 0, "ads": []})
    assert official.fetch_ilan_gov_announcements() == []
    status = official.source_status()[0]
    assert status["last_result"] == "partial"
    assert status["total_count"] == 0


def test_api_request_uses_documented_endpoint_and_public_session(monkeypatch):
    class Response:
        status = 200
        def __enter__(self):
            return self
        def __exit__(self, *args):
            return False
        def read(self, limit):
            return json.dumps({"result": {"totalCount": 0, "items": []}}).encode()

    captured = []
    def fake_open(request, timeout):
        captured.append(request)
        return Response()

    monkeypatch.setattr(official._SESSION, "open", fake_open)
    monkeypatch.setattr(official, "_SESSION_READY", False)
    monkeypatch.setattr(official, "_xsrf_token", lambda: "test-xsrf-token")
    result = official._api_post(2)
    assert result["totalCount"] == 0
    assert captured[0].full_url == official.page_url(1)  # cookie/session preflight
    api_request = captured[1]
    assert api_request.full_url == "https://www.ilan.gov.tr/api/api/services/app/Ad/AdsByFilter"
    assert api_request.method == "POST"
    assert api_request.get_header("Content-type") == "application/json-patch+json"
    assert api_request.get_header("Accept") == "text/plain"
    assert api_request.get_header("X-xsrf-token") == "test-xsrf-token"
    assert json.loads(api_request.data.decode()) == {
        "keys": {"txv": [73], "currentPage": [2]},
        "sorting": "publish_time desc",
        "skipCount": 50,
        "maxResultCount": 50,
    }


def test_api_403_falls_back_to_public_category_html_without_claiming_full_success(monkeypatch):
    def denied(page):
        raise RuntimeError("ilan.gov.tr API isteği başarısız. HTTP 403 Forbidden")

    fallback = [{"source_url": "https://www.ilan.gov.tr/ilan/1", "title": "İlan 1"}, {"source_url": "https://www.ilan.gov.tr/ilan/2", "title": "İlan 2"}]
    monkeypatch.setattr(official, "_api_post", denied)
    monkeypatch.setattr(official, "_category_html_candidates", lambda page: fallback)
    rows = official.fetch_ilan_gov_announcements()
    assert len(rows) == 2
    status = official.source_status()[0]
    assert status["last_result"] == "partial"
    assert status["candidates_found"] == 2
    assert status["total_count"] is None
    assert status["http_status"] == 403
    assert "Toplam ilan sayısı doğrulanamadı" in status["error"]


def test_sitemap_xml_extracts_only_official_personnel_detail_urls(monkeypatch):
    xml = b"""<?xml version="1.0" encoding="UTF-8"?>
    <urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
      <url><loc>https://www.ilan.gov.tr/ilan/kurum-ilanlari?adv=ABC</loc></url>
      <url><loc>https://www.ilan.gov.tr/ilan/tum-ilanlar/ihale?ats=1</loc></url>
      <url><loc>https://evil.example/ilan/kurum-ilanlari?adv=BAD</loc></url>
    </urlset>"""
    monkeypatch.setattr(official, "_get_sitemap_xml", lambda url: xml)
    assert official._sitemap_locations("https://www.ilan.gov.tr/sitemap/ads.xml") == [
        "https://www.ilan.gov.tr/ilan/kurum-ilanlari?adv=ABC"
    ]


def test_api_403_uses_official_sitemap_fallback_when_category_html_has_no_links(monkeypatch):
    monkeypatch.setattr(
        official, "_api_post",
        lambda page: (_ for _ in ()).throw(RuntimeError("HTTP 403 Forbidden")),
    )
    monkeypatch.setattr(official, "_category_html_candidates", lambda page: [])
    fallback = [{
        "source_url": "https://www.ilan.gov.tr/ilan/kurum-ilanlari?adv=SITEMAP1",
        "title": "Resmî personel ilanı",
    }]
    monkeypatch.setattr(official, "_sitemap_personnel_candidates", lambda: fallback)
    rows = official.fetch_ilan_gov_announcements()
    assert rows == fallback
    status = official.source_status()[0]
    assert status["last_result"] == "partial"
    assert status["candidates_found"] == 1
    assert status["total_count"] is None
    assert status["http_status"] == 403


def test_pdf_rules_extract_kpss_score_and_education():
    text = "Adayların KPSS P3 puan türünden en az 70,00 puan almış olması gerekir. Lisans mezunu olmak."
    rules = official._extract_pdf_rules(text)
    assert rules["kpss_score_types"] == ["P3"]
    assert rules["kpss_min_score"] == 70.0
    assert "Lisans" in rules["education_levels"]



def test_api_http_error_keeps_status_and_reason(monkeypatch):
    from urllib.error import HTTPError

    def denied(request, timeout):
        raise HTTPError(request.full_url, 403, "Forbidden", {}, io.BytesIO(b"Access denied"))

    monkeypatch.setattr(official._SESSION, "open", denied)
    try:
        official._api_post(1)
        assert False, "HTTP error expected"
    except RuntimeError as exc:
        assert "HTTP 403 Forbidden" in str(exc)
        assert "Access denied" in str(exc)


def test_source_status_records_failed_scan_details(monkeypatch):
    def fail(page):
        raise RuntimeError("HTTP 429 Too Many Requests")
    monkeypatch.setattr(official, "_api_post", fail)
    try:
        official.fetch_ilan_gov_announcements()
        assert False, "scan error expected"
    except RuntimeError:
        pass
    status = official.source_status()[0]
    assert status["last_result"] == "error"
    assert "HTTP 429" in status["error"]
