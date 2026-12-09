from app.sources import memurjet

def _page(html):
    page = memurjet._Page()
    page.feed(html)
    page.close()
    return page

def test_extract_kpss_score_type_and_minimum_from_text():
    page = _page("<p>KPSS P3 puan türünden en az 70 puan almış olmak</p>")
    facts = memurjet._extract_kpss_facts(page, "KPSS P3 puan türünden en az 70 puan almış olmak")
    assert facts["kpss_score_type"] == "P3"
    assert facts["kpss_min_score"] == "70"

def test_extract_kpss_score_from_adjacent_card_blocks():
    page = _page("<span>KPSS Puanı</span><span>P93</span><span>65</span>")
    facts = memurjet._extract_kpss_facts(page, "KPSS Puanı P93 65")
    assert facts["kpss_score_type"] == "P93"
    assert facts["kpss_min_score"] == "65"

def test_does_not_invent_kpss_requirement_when_absent():
    page = _page("<p>Başvuru şartları kurumun duyurusunda açıklanmıştır.</p>")
    assert memurjet._extract_kpss_facts(page, "Başvuru şartları kurumun duyurusunda açıklanmıştır.") == {}
