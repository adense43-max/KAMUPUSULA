from app.sources.osym import parse_announcements


def test_osym_parser_keeps_only_recruitment_links_on_official_host():
    html = """
    <a href="/Duyuru/1">Sözleşmeli Personel Alımı Başvuruları</a>
    <a href="https://evil.example/steal">Personel Alımı</a>
    <a href="/Duyuru/2">KPSS başvuru tarihleri</a>
    <a href="/Duyuru/1">Sözleşmeli Personel Alımı Başvuruları</a>
    """
    rows = parse_announcements(html)
    assert len(rows) == 1
    assert rows[0]["title"] == "Sözleşmeli Personel Alımı Başvuruları"
    assert rows[0]["source_url"] == "https://www.osym.gov.tr/Duyuru/1"
    assert rows[0]["source_name"] == "ÖSYM"


def test_osym_parser_rejects_non_https_and_external_redirect_targets():
    html = """
    <a href="http://www.osym.gov.tr/Duyuru/1">Memur Alımı</a>
    <a href="//evil.example/ilan">Memur Alımı</a>
    """
    assert parse_announcements(html) == []


def test_osym_parser_detects_personnel_entry_exam_announcements():
    html = '<a href="/Duyuru/personel">Sözleşmeli Bilişim Personeli Giriş Sınavı: Başvuruların Alınması</a>'
    rows = parse_announcements(html)
    assert len(rows) == 1
    assert rows[0]["source_url"] == "https://www.osym.gov.tr/Duyuru/personel"


def test_osym_parser_detects_expert_assistant_recruitment_announcements():
    html = '<a href="/Duyuru/uzman">2026 ÖSYM Uzman Yardımcılığı Sınavı</a>'
    assert len(parse_announcements(html)) == 1



def test_official_source_status_reports_unimplemented_and_scan_results(monkeypatch):
    from app.sources import official

    monkeypatch.setattr(official, "fetch_osym", lambda: [{
        "title": "Sözleşmeli Personel Alımı", "institution": "ÖSYM",
        "description": "test", "source_url": "https://www.osym.gov.tr/Duyuru/test",
        "source_name": "ÖSYM",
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
