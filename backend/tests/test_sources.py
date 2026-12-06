from app.sources import official


def test_memurobotu_page_urls():
    assert official.page_url(1) == "https://memurobotu.com/ilanlar/tumu"
    assert official.page_url(2) == "https://memurobotu.com/ilanlar/tumu?sayfa=2"


def test_listing_links_only_accept_memurobotu_detail_pages():
    html = """
    <a href="/ilan/ornek-personel-alimi-123">Örnek kurum personel alımı</a>
    <a href="/ilanlar/tumu?sayfa=2">2</a>
    <a href="https://evil.example/ilan/kotu">Harici</a>
    <a href="http://memurobotu.com/ilan/http">HTTP</a>
    """
    links, _ = official._listing_links(html)
    assert links == [("https://memurobotu.com/ilan/ornek-personel-alimi-123", "Örnek kurum personel alımı")]


def test_pagination_and_total_count_are_detected():
    html = """
    <p>218 açık ilan</p>
    <a href="/ilan/ornek-1">İlan 1</a>
    <a href="/ilan/ornek-2">İlan 2</a>
    <a href="/ilanlar/tumu?sayfa=2">2</a>
    <a href="/ilanlar/tumu?sayfa=11">11</a>
    """
    links, parser = official._listing_links(html)
    assert len(links) == 2
    assert official._count(html) == 218
    assert official._pages(parser) == 11


def test_detail_parser_extracts_official_link_deadline_quota_and_rules(monkeypatch):
    html = """
    <h1>7 Uzman ve Destek Personel Alımı</h1>
    <a href="/kurum/oran">Orta Anadolu Kalkınma Ajansı</a>
    <p>Sözleşmeli personel</p>
    <p>Son başvuru 3 Aralık 2026</p>
    <p>Kontenjan 7 kişi</p>
    <p>Kayseri, Sivas, Yozgat</p>
    <p>Lisans KPSS P3 puan türünden en az 80 puan</p>
    <a href="https://kariyerkapisi.gov.tr/isealim">Resmî ilanı aç</a>
    """
    monkeypatch.setattr(official, "_get", lambda url: html)
    row = official._detail("https://memurobotu.com/ilan/oran-7-uzman")
    assert row["title"] == "7 Uzman ve Destek Personel Alımı"
    assert row["institution"] == "Orta Anadolu Kalkınma Ajansı"
    assert row["deadline"] == "2026-12-03"
    assert row["vacancy_count"] == 7
    assert row["recruitment_type"] == "Sözleşmeli personel"
    assert row["application_method"] is None
    assert row["source_url"] == "https://kariyerkapisi.gov.tr/isealim"
    assert row["source_name"] == "Resmî kurum duyurusu"
    assert row["last_checked_at"]
    assert row["eligibility_rules"]["kpss_score_types"] == ["P3"]


def test_fetch_scans_every_page_and_reports_complete(monkeypatch):
    calls = []
    page1 = """
      <p>2 açık ilan</p>
      <a href="/ilan/ornek-1">İlan 1</a>
      <a href="/ilanlar/tumu?sayfa=2">2</a>
    """
    page2 = '<p>2 açık ilan</p><a href="/ilan/ornek-2">İlan 2</a>'
    monkeypatch.setattr(official, "_get", lambda url: (
        calls.append(url) or (page1 if "sayfa=2" not in url else page2)
    ) if "/ilan/" not in url else "<h1>Detay</h1>")
    monkeypatch.setattr(official, "_detail", lambda url, label: {
        "title": label, "institution": "Örnek kurum", "description": "",
        "source_url": url, "source_name": official.SOURCE_NAME,
        "pdf_url": None, "eligibility_rules": {}, "city": None,
        "deadline": None, "recruitment_type": None, "vacancy_count": None,
        "application_method": None,
    })
    rows = official.fetch_memurobotu_announcements()
    assert len(rows) == 2
    assert calls == [official.page_url(1), official.page_url(2)]
    status = official.source_status()[0]
    assert status["key"] == "MEMUROBOTU"
    assert status["last_result"] == "success"
    assert status["candidates_found"] == 2
    assert status["total_count"] == 2
    assert status["pages_checked"] == 2


def test_detail_parser_extracts_separate_dates_positions_and_pdf(monkeypatch):
    html = """
    <h1>Personel Alımı</h1>
    <p>İlan başlangıç tarihi: 1 Aralık 2026</p>
    <p>Başvuru başlangıç tarihi: 2 Aralık 2026</p>
    <p>Başvuru bitiş tarihi: 10 Aralık 2026</p>
    <h2>Kadro dağılımı</h2>
    <p>2 Mühendis</p>
    <p>3 Büro Personeli</p>
    <h2>Başvuru şartları</h2>
    <p>KPSS P3 en az 70</p>
    <a href="https://example.gov.tr/ilan.pdf">İlan PDF</a>
    """
    monkeypatch.setattr(official, "_get", lambda url: html)
    monkeypatch.setattr(official, "_get_pdf", lambda url: "")
    row = official._detail("https://memurobotu.com/ilan/personel-alimi")
    assert row["announcement_start_date"] == "2026-12-01"
    assert row["application_start_date"] == "2026-12-02"
    assert row["application_end_date"] == "2026-12-10"
    assert row["deadline"] == "2026-12-10"
    assert row["positions"] == ["2 Mühendis", "3 Büro Personeli"]
    assert row["pdf_url"] == "https://example.gov.tr/ilan.pdf"


def test_pdf_text_is_primary_notice_and_publication_date(monkeypatch):
    html = """
    <h1>Örnek Personel Alımı</h1>
    <p>Paylaş</p><p>Yazdır</p><p>Favorilere ekle</p>
    <a href="https://example.gov.tr/duyuru.pdf">Resmî ilan PDF</a>
    """
    pdf_text = """T.C. ÖRNEK ÜNİVERSİTESİ
    İLAN DUYURUSU
    Yayın tarihi: 02.12.2026
    Üniversitemize personel alımı yapılacaktır.
    Başvurular 10 Aralık 2026 tarihinde sona erecektir.
    """
    monkeypatch.setattr(official, "_get", lambda url: html)
    monkeypatch.setattr(official, "_get_pdf", lambda url: pdf_text)
    row = official._detail("https://memurobotu.com/ilan/ornek-personel")
    assert row["announcement_start_date"] == "2026-12-02"
    assert "Üniversitemize personel alımı" in row["description"]
    assert "Paylaş" not in row["description"]
    assert "Yazdır" not in row["description"]
    assert row["source_url"] == "https://example.gov.tr/duyuru.pdf"
    assert row["source_name"] == "Resmî ilan PDF'i"


def test_pdf_publication_date_requires_an_explicit_label():
    assert official._pdf_publication_date("Yayın tarihi: 01.12.2026") == "2026-12-01"
    assert official._pdf_publication_date("Son başvuru tarihi: 10.12.2026") is None
    assert official._pdf_publication_date("Belgede geçen tarih 10.12.2026") is None


def test_empty_source_is_not_reported_as_success(monkeypatch):
    monkeypatch.setattr(official, "_get", lambda url: "<p>0 açık ilan</p>")
    try:
        official.fetch_memurobotu_announcements()
        assert False, "empty source should fail"
    except RuntimeError:
        pass
    assert official.source_status()[0]["last_result"] == "error"


def test_numeric_dates_are_normalized():
    assert official._date("03.12.2026") == "2026-12-03"
    assert official._date("3/12/2026") == "2026-12-03"



def test_detail_parser_copies_source_summary_and_position_cards(monkeypatch):
    html = """
    <h1>Uzman Alımı</h1>
    <dl class="boxes">
      <div><dt>Puan şartı</dt><dd>Puan şartı yok</dd></div>
      <div><dt>Sınav türü</dt><dd>Sözlü sınav</dd></div>
      <div><dt>Başvuru yeri</dt><dd><a href="https://kariyerkapisi.gov.tr/isealim">kariyerkapisi.gov.tr</a></dd></div>
    </dl>
    <h2>Kadrolar</h2>
    <table><tbody><tr>
      <th scope="row">Uzman<details><summary>Kadro ayrıntıları</summary>
        <dl>
          <div><dt>Görev Tanımı</dt><dd>Planlama ve araştırma yapmak.</dd></div>
          <div><dt>Tercih Sebepleri</dt><dd>Yüksek lisans mezunu olmak.</dd></div>
        </dl>
      </details></th>
      <td data-label="Kontenjan">2 kişi</td>
      <td data-label="Eğitim">Lisans</td>
      <td data-label="Sınav türü">Sözlü Sınav</td>
    </tr></tbody></table>
    """
    monkeypatch.setattr(official, "_get", lambda url: html)
    row = official._detail("https://memurobotu.com/ilan/uzman-alimi")
    rules = row["eligibility_rules"]
    assert rules["score_requirement"] == "Puan şartı yok"
    assert rules["exam_type"] == "Sözlü sınav"
    assert rules["application_place"] == "kariyerkapisi.gov.tr"
    assert rules["position_details"][0]["title"] == "Uzman"
    assert rules["position_details"][0]["vacancy"] == "2 kişi"
    assert rules["position_details"][0]["education"] == "Lisans"
    assert rules["position_details"][0]["duty"] == "Planlama ve araştırma yapmak."
    assert rules["position_details"][0]["preferences"] == "Yüksek lisans mezunu olmak."


def test_detail_parser_uses_listing_card_metadata_when_detail_is_sparse(monkeypatch):
    html = "<h1>7 Uzman ve Destek Personel Alımı</h1><p>Başvuru şartları detay sayfasında.</p>"
    monkeypatch.setattr(official, "_get", lambda url: html)
    label = ("Songün Orta Anadolu Kalkınma Ajansı 7 Uzman ve Destek Personel Alımı "
             "Sözleşmeli personel Lisans KPSS P3 3 il Son gün 3 Aralık")
    row = official._detail("https://memurobotu.com/ilan/oran-7-uzman", label)
    assert row["recruitment_type"] == "Sözleşmeli personel"
    assert row["vacancy_count"] == 7
    assert row["deadline"] == "2026-12-03"
    assert "education_levels" not in row["eligibility_rules"]
    assert row["eligibility_rules"]["kpss_score_types"] == ["P3"]



def test_detail_parser_does_not_treat_application_portal_as_official_notice(monkeypatch):
    html = """
    <h1>Öğretim Üyesi Alımı</h1>
    <p>İlan başlangıç tarihi: 24 Aralık 2026</p>
    <p>Son başvuru tarihi: 7 Aralık 2026</p>
    <p>Cinsiyet şartı: Kadın</p>
    <p>Başvuru yeri: İstanbul Medeniyet Üniversitesi UBYS</p>
    <a href="https://ubys.medeniyet.edu.tr/">Başvuru sistemi</a>
    <p>Erkek adaylar için özel koşullar uygulanır.</p>
    """
    monkeypatch.setattr(official, "_get", lambda url: html)
    row = official._detail("https://memurobotu.com/ilan/ogretim-uyesi")
    assert row["announcement_start_date"] is None
    assert row["application_end_date"] == "2026-12-07"
    assert row["source_url"] == "https://memurobotu.com/ilan/ogretim-uyesi"
    assert row["application_method"] == "https://ubys.medeniyet.edu.tr/"
    assert row["eligibility_rules"]["gender"] == "Kadın"
    assert row["source_name"] == "MemuRobotu (ikincil kaynak)"


def test_detail_parser_does_not_infer_gender_from_unlabelled_position_text(monkeypatch):
    html = """
    <h1>Öğretim Üyesi Alımı</h1>
    <p>Erkek adaylar için özel koşullar uygulanır.</p>
    <p>Son başvuru tarihi: 7 Aralık 2026</p>
    """
    monkeypatch.setattr(official, "_get", lambda url: html)
    row = official._detail("https://memurobotu.com/ilan/akademik-alim")
    assert "gender" not in row["eligibility_rules"]



def test_detail_parser_extracts_explicit_application_portal_as_separate_link(monkeypatch):
    html = """
    <h1>Öğretim Üyesi Alımı</h1>
    <p>Başvuru yeri: İstanbul Medeniyet Üniversitesi UBYS</p>
    <a href="https://ubys.medeniyet.edu.tr/">ubys.medeniyet.edu.tr</a>
    <a href="https://kamuilan.sbb.gov.tr/">Kamu İlan Sistemi</a>
    """
    monkeypatch.setattr(official, "_get", lambda url: html)
    row = official._detail("https://memurobotu.com/ilan/akademik-alim")
    assert row["source_url"] == "https://memurobotu.com/ilan/akademik-alim"
    assert row["application_method"] == "https://ubys.medeniyet.edu.tr/"



def test_detail_parser_drops_publication_date_after_deadline(monkeypatch):
    html = """
    <h1>27 Öğretim Üyesi Alımı</h1>
    <p>Yayın tarihi: 24 Aralık 2026</p>
    <p>Son başvuru tarihi: 7 Aralık 2026</p>
    <p>Kontenjan: 27 kişi</p>
    """
    monkeypatch.setattr(official, "_get", lambda url: html)
    row = official._detail("https://memurobotu.com/ilan/ogretim-uyesi")
    assert row["announcement_start_date"] is None
    assert row["deadline"] == "2026-12-07"
    assert row["_invalid_announcement_start_date"] is True


def test_publication_date_is_extracted_from_official_page_metadata_and_labels():
    html = """
    <html><head><meta property="article:published_time" content="2026-12-04T09:30:00+03:00"></head>
    <body><h1>Örnek ilan</h1><p>Son başvuru tarihi: 20.12.2026</p></body></html>
    """
    parser = official._HTML()
    parser.feed(html)
    parser.close()
    assert official._html_publication_date(html, parser.blocks, " ".join(x[1] for x in parser.blocks)) == "2026-12-04"


def test_publication_date_from_page_does_not_use_application_dates():
    html = "<h1>Örnek ilan</h1><p>Başvuru başlangıç tarihi: 02.12.2026</p><p>Son başvuru tarihi: 10.12.2026</p>"
    parser = official._HTML()
    parser.feed(html)
    parser.close()
    assert official._html_publication_date(html, parser.blocks, " ".join(x[1] for x in parser.blocks)) is None


def test_publication_date_extracts_visible_yayin_label_and_future_dates():
    html = "<h1>Örnek ilan</h1><p>Yayın: 08.12.2026</p><p>Son başvuru tarihi: 20.12.2026</p>"
    parser = official._HTML()
    parser.feed(html)
    parser.close()
    assert official._html_publication_date(html, parser.blocks, " ".join(x[1] for x in parser.blocks)) == "2026-12-08"


def test_date_parser_accepts_iso_and_turkish_month_names():
    assert official._date("2026-12-06T09:30:00+03:00") == "2026-12-06"
    assert official._date("6 Aralık 2026") == "2026-12-06"



def test_detail_finds_pdf_linked_from_selected_official_notice(monkeypatch):
    source_html = """
    <h1>Personel Alımı</h1>
    <a href="https://kurum.gov.tr/duyuru">Resmî ilanı aç</a>
    """
    monkeypatch.setattr(official, "_get", lambda url: source_html)
    monkeypatch.setattr(official, "_find_official_pdf",
                        lambda url: "https://kurum.gov.tr/dosyalar/ilan.pdf")
    monkeypatch.setattr(official, "_get_pdf",
                        lambda url: "Üniversitemize personel alımı yapılacaktır. " * 8)
    row = official._detail("https://memurobotu.com/ilan/personel-alimi")
    assert row["pdf_url"] == "https://kurum.gov.tr/dosyalar/ilan.pdf"
    assert "Üniversitemize personel alımı" in row["description"]



def test_kpss_extractor_reads_score_type_without_inventing_minimum_from_weighted_score():
    text = """
    Var ise 2026 yılına ait KPSS P3 belgesi.
    KPSSP3 puanının yüzde yetmişi (%70) esas alınarak sıralama yapılacaktır.
    KPSS puanı olmayan adayın KPSS puanı 70 olarak dikkate alınır.
    Sınavdan en az 70 puan alınması zorunludur.
    """
    facts = official._extract_kpss_facts(text)
    assert facts["kpss_score_types"] == ["P3"]
    assert facts["kpss_min_score"] is None


def test_kpss_extractor_reads_explicit_minimum_thresholds():
    assert official._extract_kpss_facts("KPSS P3 puan türünden en az 60 puan almak gerekir.") == {
        "kpss_score_types": ["P3"], "kpss_min_score": 60
    }
    assert official._extract_kpss_facts("KPSS puanı en az 65 olmalıdır.")["kpss_min_score"] == 65


def test_multi_position_notice_keeps_common_kpss_requirements(monkeypatch):
    html = """
    <h1>İki Pozisyon İçin Personel Alımı</h1>
    <h2>Kadrolar</h2>
    <table><tbody>
      <tr><th scope="row">Bilişim Personeli 1</th><td data-label="Kontenjan">1 kişi</td><td data-label="Eğitim">Lisans</td></tr>
      <tr><th scope="row">Bilişim Personeli 2</th><td data-label="Kontenjan">1 kişi</td><td data-label="Eğitim">Lisans</td></tr>
    </tbody></table>
    <p>Başvuru değerlendirmesinde KPSSP3 puanının yüzde yetmişi (%70) esas alınacaktır.</p>
    <p>KPSS puanı olmayan adayın puanı 70 olarak dikkate alınır.</p>
    """
    monkeypatch.setattr(official, "_get", lambda url: html)
    row = official._detail("https://memurobotu.com/ilan/iki-pozisyon")
    assert row["eligibility_rules"]["kpss_score_types"] == ["P3"]
    assert "kpss_min_score" not in row["eligibility_rules"]


def test_detail_uses_official_html_when_no_pdf_is_available(monkeypatch):
    source_html = """
    <h1>Personel alım ilanı</h1>
    <p>Selçuk Üniversitesi</p>
    <a href="https://www.selcuk.edu.tr/duyuru/personel-alimi">Resmî ilan metni</a>
    """
    official_text = (
        "Selçuk Üniversitesi sözleşmeli bilişim personeli alacaktır. "
        "Adayların başvuruları elektronik ortamda alınacaktır. "
        "Başvuru şartları arasında ilgili lisans programından mezuniyet ve "
        "KPSS P3 puan türü bulunmaktadır. Son başvuru tarihi kurum duyurusunda belirtilmiştir."
    )
    monkeypatch.setattr(official, "_get", lambda url: source_html)
    monkeypatch.setattr(official, "_find_official_pdf", lambda url: None)
    monkeypatch.setattr(official, "_get_official_notice_text",
                        lambda url: (official_text, [("p", official_text)]))

    item = official._detail("https://memurobotu.com/ilan/selcuk-universitesi-personel-alimi/")

    assert item["pdf_url"] is None
    assert item["summary_source"] == "official_html"
    assert "Selçuk Üniversitesi sözleşmeli bilişim personeli" in item["description"]
