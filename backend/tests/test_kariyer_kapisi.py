from app.sources import kariyer_kapisi as source


def test_plain_text_removes_bbcode_and_preserves_paragraphs():
    raw = "[b]GENEL ŞARTLAR[/b]\n<p>KPSS P3 puan türünden en az 70 puan.</p>\n[url=https://kariyerkapisi.gov.tr/Ups/Evraklar/ilan.pdf]İlan PDF[/url]"
    text = source._plain_text(raw)
    assert "GENEL ŞARTLAR" in text
    assert "KPSS P3" in text
    assert "İlan PDF" in text


def test_public_detail_maps_dates_positions_and_source():
    listing = {
        "guid": "abc-123",
        "ilanBaslik": "Uzman Yardımcısı Alımı",
        "kurumAdi": "Örnek Bakanlık",
        "birimAdi": "Taşra Teşkilatı",
        "ilanTuru": "Sözleşmeli Personel",
        "ilanTipi": 1,
        "basTarih": "2026-12-01T09:00:00",
        "bitTarih": "2026-12-14T23:59:00",
        "yayinTarihi": "2026-11-29T10:00:00",
    }
    detail = {
        "ilanMetni": (
            "<p>Başvurular alınacaktır.</p>"
            "<p>KPSS P3 puan türünden en az 70 puan.</p>"
            "[url=https://kariyerkapisi.gov.tr/Ups/Evraklar/ilan.pdf]İlan PDF[/url]"
        )
    }
    positions = [{
        "ilanBaslik": "Uzman Yardımcısı",
        "unvan": "Uzman",
        "hizmetSinifi": "Genel İdare",
        "kontenjanList": [{"il": "Ankara", "kontenjan": 2}],
        "degerlemeAsamaList": [{"asamaAdi": "Sözlü Sınav", "agirlik": 100}],
    }]
    item = source._detail_to_candidate(listing, detail, positions)
    assert item["title"] == "Uzman Yardımcısı Alımı"
    assert item["institution"] == "Örnek Bakanlık – Taşra Teşkilatı"
    assert item["source_name"] == "Kariyer Kapısı"
    assert item["source_url"] == "https://kariyerkapisi.gov.tr/IlanDetay?i=abc-123"
    assert item["announcement_start_date"] == "2026-11-29"
    assert item["application_start_date"] == "2026-12-01"
    assert item["application_end_date"] == "2026-12-14"
    assert item["deadline"] == "2026-12-14"
    assert item["vacancy_count"] == 2
    assert item["city"] == "Ankara"
    assert item["pdf_url"] == "https://kariyerkapisi.gov.tr/Ups/Evraklar/ilan.pdf"
    assert item["eligibility_rules"]["kpss_score_types"] == ["P3"]
    assert item["eligibility_rules"]["kpss_min_score"] == 70


def test_fetch_reads_public_list_then_detail_and_positions(monkeypatch):
    listing = {
        "guid": "guid-1",
        "ilanBaslik": "Kamu Personeli Alımı",
        "kurumAdi": "Örnek Kurum",
        "ilanTipi": 1,
        "basTarih": "2026-12-01T00:00:00",
        "bitTarih": "2026-12-20T00:00:00",
    }
    calls = []

    def fake_post(path, payload, **kwargs):
        calls.append((path, payload))
        if path == "/ilan/GetIseAlimPage":
            return {"searchIlan": [listing], "totalCount": 1}
        if path == "/ilan/GetIlanPreviewPublic":
            return {"ilanMetni": "<p>Bu duyuruda kamu personeli alımı yapılacaktır.</p>"}
        if path == "/altilan/GetAltIlanInfoByIlanIdPublic":
            return [{"ilanBaslik": "Memur", "kontenjanList": [{"il": "Bursa", "kontenjan": 3}]}]
        raise AssertionError(path)

    monkeypatch.setattr(source, "_post_json", fake_post)
    rows = source.fetch_kariyer_kapisi_announcements()
    assert len(rows) == 1
    assert rows[0]["source_name"] == "Kariyer Kapısı"
    assert rows[0]["vacancy_count"] == 3
    assert [x[0] for x in calls] == [
        "/ilan/GetIseAlimPage",
        "/ilan/GetIlanPreviewPublic",
        "/altilan/GetAltIlanInfoByIlanIdPublic",
    ]
    status = source.source_status()[0]
    assert status["key"] == "KARIYER_KAPISI"
    assert status["last_result"] == "success"
    assert status["candidates_found"] == 1


def test_empty_unverifiable_response_is_error_not_false_zero(monkeypatch):
    monkeypatch.setattr(source, "_post_json", lambda *a, **k: {"searchIlan": []})
    try:
        source.fetch_kariyer_kapisi_announcements()
        assert False, "An empty response without a verified count must fail"
    except source.KariyerKapisiError:
        pass
    assert source.source_status()[0]["last_result"] == "error"


def test_zero_is_success_only_when_api_explicitly_reports_zero(monkeypatch):
    monkeypatch.setattr(source, "_post_json", lambda *a, **k: {"searchIlan": [], "totalCount": 0})
    assert source.fetch_kariyer_kapisi_announcements() == []
    assert source.source_status()[0]["last_result"] == "success"
