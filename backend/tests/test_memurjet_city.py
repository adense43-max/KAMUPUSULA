from app.sources import memurjet


def _page(html):
    page = memurjet._Page()
    page.feed(html)
    page.close()
    return page


def test_city_extraction_accepts_a_labelled_turkish_province():
    page = _page("<div><span>Çalışma yeri</span><span>İstanbul</span></div>")
    assert memurjet._extract_city(page) == "İstanbul"


def test_city_extraction_supports_multiple_provinces_in_one_field():
    page = _page("<div><span>Görev yeri: İstanbul, Ankara</span></div>")
    assert memurjet._extract_city(page) == "İstanbul, Ankara"


def test_city_extraction_does_not_guess_from_unrelated_page_text():
    page = _page(
        "<div><span>İl</span><span>Personel alımı duyurusu</span>"
        "<p>İstanbul'daki diğer ilanlar</p></div>"
    )
    assert memurjet._extract_city(page) is None


def test_city_extraction_ignores_navigation_city_lists_without_a_field_label():
    page = _page("<nav><span>Şehirler</span><span>İstanbul</span></nav>")
    assert memurjet._extract_city(page) is None
