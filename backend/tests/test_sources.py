from app.sources import official


def test_category_url_is_newest_first_and_starts_at_first_page():
    url = official.page_url(1)
    assert url == (
        "https://www.ilan.gov.tr/ilan/tum-ilanlar/personel-alimi"
        "?currentPage=1&order=desc&field=publish_time&ats=5"
    )


def test_only_same_host_personnel_detail_links_are_accepted():
    html = """
    <a href="/ilan/kurum-ilanlari?adv=M057236">Kamu-Akademik Personel ilanı</a>
    <a href="/ilan/tum-ilanlar/ihale?ats=1">İhale duyuruları</a>
    <a href="/ilan/tum-ilanlar/personel-alimi?ats=5">Personel Alımı</a>
    <a href="https://evil.example/ilan/kurum-ilanlari?adv=ABC">Personel ilanı</a>
    <a href="http://www.ilan.gov.tr/ilan/kurum-ilanlari?adv=HTTP">HTTP ilan</a>
    """
    parser = official._Links()
    parser.feed(html)
    accepted = [
        (official.urljoin(official.page_url(1), href), label)
        for href, label in parser.links
        if href and official._is_detail_url(official.urljoin(official.page_url(1), href))
    ]
    assert len(accepted) == 1
    assert accepted[0][0] == "https://www.ilan.gov.tr/ilan/kurum-ilanlari?adv=M057236"


def test_fetch_collects_only_ilan_gov_and_keeps_candidates_pending(monkeypatch):
    html = """
    <html><body>
      <a href="/ilan/kurum-ilanlari?adv=M057236">Kamu-Akademik Personel ilanı</a>
      <a href="/ilan/kurum-ilanlari?adv=M057237">Belediye Personel Alımı</a>
      <a href="/ilan/tum-ilanlar/ihale?ats=1">İhale</a>
    </body></html>
    """
    requested = []
    monkeypatch.setattr(official, "_get", lambda url: requested.append(url) or html)
    rows = official.fetch_ilan_gov_announcements()

    assert len(rows) == 2
    assert all(row["source_name"] == "ilan.gov.tr – Personel Alımı" for row in rows)
    assert all(row["source_url"].startswith("https://www.ilan.gov.tr/ilan/kurum-ilanlari?") for row in rows)
    assert all(row["institution"] == "İlan sahibi kurum incelemede doğrulanacak" for row in rows)
    assert requested[0] == official.page_url(1)
    assert len(requested) == 3  # category page + two public detail pages

    status = official.source_status()
    assert len(status) == 1
    assert status[0]["key"] == "ILAN_GOV"
    assert status[0]["last_result"] == "success"
    assert status[0]["sort"] == "publish_time_desc"


def test_empty_dynamic_category_is_not_reported_as_zero_confirmed_listings(monkeypatch):
    monkeypatch.setattr(official, "_get", lambda url: "<html><body>iframe</body></html>")
    assert official.fetch_ilan_gov_announcements() == []
    status = official.source_status()[0]
    assert status["last_result"] == "partial"
    assert "JavaScript/iframe" in status["error"]



def test_pdf_rules_extract_kpss_score_and_education():
    text = "Adayların KPSS P3 puan türünden en az 70,00 puan almış olması gerekir. Lisans mezunu olmak."
    rules = official._extract_pdf_rules(text)
    assert rules["kpss_score_types"] == ["P3"]
    assert rules["kpss_min_score"] == 70.0
    assert "Lisans" in rules["education_levels"]
