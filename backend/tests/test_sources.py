from app.sources.osym import is_kpss_central_placement, parse_announcements


def test_osym_parser_keeps_only_kpss_central_placement_links():
    html = """
    <a href="/Duyuru/1">KPSS-2026/2 Tercih Kılavuzu ve Tercih İşlemleri</a>
    <a href="/Duyuru/2">KPSS-2026/2 Yerleştirme Sonuçlarının Açıklanması</a>
    <a href="/Duyuru/3">KPSS Lisans Başvuru Tarihleri</a>
    <a href="/Duyuru/4">Sözleşmeli Personel Alımı Başvuruları</a>
    <a href="https://evil.example/steal">KPSS-2026/2 Tercih Kılavuzu</a>
    <a href="/Duyuru/1">KPSS-2026/2 Tercih Kılavuzu ve Tercih İşlemleri</a>
    """
    rows = parse_announcements(html)
    assert len(rows) == 2
    assert rows[0]["title"] == "KPSS-2026/2 Tercih Kılavuzu ve Tercih İşlemleri"
    assert rows[0]["source_url"] == "https://www.osym.gov.tr/Duyuru/1"
    assert rows[0]["source_name"] == "ÖSYM – KPSS Merkezi Yerleştirme"
    assert rows[1]["source_url"] == "https://www.osym.gov.tr/Duyuru/2"


def test_osym_parser_rejects_non_https_and_external_links():
    html = """
    <a href="http://www.osym.gov.tr/Duyuru/1">KPSS-2026/2 Tercih Kılavuzu</a>
    <a href="//evil.example/ilan">KPSS-2026/2 Tercih Kılavuzu</a>
    """
    assert parse_announcements(html) == []


def test_osym_filter_rejects_unrelated_exam_and_recruitment_notices():
    assert not is_kpss_central_placement("KPSS Lisans başvuru tarihleri")
    assert not is_kpss_central_placement("ÖSYM uzman yardımcılığı alım ilanı")
    assert not is_kpss_central_placement("Sözleşmeli personel alımı")
    assert is_kpss_central_placement("KPSS-2026/2 Merkezi Yerleştirme Tercih Kılavuzu")
    assert is_kpss_central_placement("KPSS-2026/2 Yerleştirme Sonuçlarının Açıklanması")


def test_official_source_status_reports_unimplemented_and_scan_results(monkeypatch):
    from app.sources import official

    monkeypatch.setattr(official, "fetch_osym", lambda: [{
        "title": "KPSS-2026/2 Tercih Kılavuzu", "institution": "ÖSYM",
        "description": "test", "source_url": "https://www.osym.gov.tr/Duyuru/test",
        "source_name": "ÖSYM – KPSS Merkezi Yerleştirme",
    }])
    monkeypatch.setattr(official, "_resmi_gazete", lambda: [])
    monkeypatch.setattr(official, "_get", lambda url: "<html><body></body></html>")

    rows = official.fetch_all_announcements()
    assert len(rows) == 1
    status = {item["key"]: item for item in official.source_status()}
    assert status["OSYM"]["last_result"] == "success"
    assert status["OSYM"]["candidates_found"] == 1
    assert status["RESMI_GAZETE"]["last_result"] == "success"
    assert status["KARIYER_KAPISI"]["last_result"] == "partial"
    assert "dinamik ilan verisi" in status["KARIYER_KAPISI"]["error"]
    assert status["SBB_KAMU_ILAN"]["last_result"] == "success"
    assert status["ILAN_GOV"]["last_result"] == "success"
    assert status["ISKUR"]["last_result"] == "not_implemented"
    assert "güvenlik kontrolü" in status["ISKUR"]["error"].casefold()



def test_ilan_gov_crawler_uses_only_personnel_category_detail_links(monkeypatch):
    from app.sources import official

    source_url = official.SOURCES["ILAN_GOV"]["url"]
    assert source_url == "https://www.ilan.gov.tr/ilan/tum-ilanlar/personel-alimi?ats=5"

    html = """
    <a href="/ilan/kurum-ilanlari?adv=M057236">Kamu-Akademik Personel ilanı</a>
    <a href="/ilan/tum-ilanlar/ihale?ats=1">İhale duyuruları</a>
    <a href="/ilan/tum-ilanlar/personel-alimi?ats=5">Personel Alımı</a>
    <a href="https://evil.example/ilan/kurum-ilanlari?adv=ABC">Personel ilanı</a>
    """
    monkeypatch.setattr(official, "_get", lambda url: html)
    monkeypatch.setattr(official, "fetch_osym", lambda: [])
    monkeypatch.setattr(official, "_resmi_gazete", lambda: [])
    rows = official.fetch_all_announcements()
    ilan_rows = [row for row in rows if row["source_name"] == official.SOURCES["ILAN_GOV"]["name"]]
    assert len(ilan_rows) == 1
    assert ilan_rows[0]["source_url"] == "https://www.ilan.gov.tr/ilan/kurum-ilanlari?adv=M057236"
