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


def test_kpss_does_not_collect_other_score_codes_nearby_on_page():
    page = _page(
        "<p>KPSS P3 puan türünden en az 70 puan</p>"
        "<p>Örnek puan türleri P93 ve P94 hakkında açıklama</p>"
    )
    facts = memurjet._extract_kpss_facts(
        page,
        "KPSS P3 puan türünden en az 70 puan. Örnek puan türleri P93 ve P94 hakkında açıklama."
    )
    assert facts["kpss_score_types"] == ["P3"]


def test_kpss_keeps_multiple_codes_only_when_explicitly_attached():
    page = _page("<p>KPSS P3, P93 ve P94 puan türlerinden biri</p>")
    facts = memurjet._extract_kpss_facts(page, "KPSS P3, P93 ve P94 puan türlerinden biri")
    assert facts["kpss_score_types"] == ["P3", "P93", "P94"]


def test_deadline_requires_date_immediately_after_label():
    text = "Başvuru başlangıcı 01.12.2026 Son başvuru 18.12.2026 İlan tarihi 20.11.2026"
    assert memurjet._date_after_label(text, "Son başvuru") == "2026-12-18"


def test_deadline_does_not_borrow_a_later_unrelated_date():
    text = "Son başvuru tarihi açıklanacaktır. İlan tarihi 20.11.2026"
    assert memurjet._date_after_label(text, "Son başvuru") is None


def test_deadline_accepts_application_end_label_variant():
    text = "Başvuru bitiş tarihi: 8 Aralık 2026"
    assert memurjet._date_after_label(text, "Başvuru bitiş") == "2026-12-08"


def test_ignores_global_kpss_filter_chips_when_they_are_not_a_requirement():
    page = _page(
        "<span>KPSS Puan Türü</span><span>P3</span>"
        "<span>P93</span><span>P94</span>"
    )
    facts = memurjet._extract_kpss_facts(page, "KPSS Puan Türü P3 P93 P94")
    assert facts["kpss_score_types"] == ["P3"]


def test_position_requirements_remain_attached_to_their_own_position():
    section = {
        "title": "Pozisyonlar",
        "content": [
            "Destek Personeli (Temizlik)",
            "Herhangi bir ortaöğretim programı",
            "P94 ≥ 50",
            "Mühendis (Gıda)",
            "Gıda Mühendisliği, Gıda İşleme Mühendisliği",
            "P3 ≥ 70",
        ],
    }
    details = memurjet._extract_position_details(section)
    assert details == [
        {
            "position": "Destek Personeli (Temizlik)",
            "education_levels": ["Herhangi bir ortaöğretim programı"],
            "kpss_score_types": ["P94"],
            "kpss_min_score": "50",
        },
        {
            "position": "Mühendis (Gıda)",
            "departments": ["Gıda Mühendisliği, Gıda İşleme Mühendisliği"],
            "kpss_score_types": ["P3"],
            "kpss_min_score": "70",
        },
    ]


def test_position_parser_does_not_assign_next_position_conditions_backwards():
    section = {
        "title": "Pozisyonlar",
        "content": [
            "Destek Personeli (Temizlik)",
            "Herhangi bir ortaöğretim programı",
            "Mühendis (Gıda)",
            "Gıda Mühendisliği",
            "P3 ≥ 70",
        ],
    }
    details = memurjet._extract_position_details(section)
    assert details[0]["education_levels"] == ["Herhangi bir ortaöğretim programı"]
    assert "kpss_score_types" not in details[0]
    assert details[1]["kpss_score_types"] == ["P3"]
    assert details[1]["kpss_min_score"] == "70"


def test_position_parser_reads_score_type_and_score_from_adjacent_spans():
    section = {
        "title": "Pozisyonlar",
        "content": ["Destek Personeli (Temizlik)", "KPSS", "P94", "50"],
    }
    details = memurjet._extract_position_details(section)
    assert details[0]["kpss_score_types"] == ["P94"]
    assert details[0]["kpss_min_score"] == "50"


def test_html_table_keeps_position_title_quota_and_education_on_same_row():
    page = _page(
        "<table><thead><tr><th>Ünvan</th><th>Kadro</th><th>Öğrenim</th></tr></thead>"
        "<tbody><tr><td>Profesör</td><td>1</td>"
        "<td>Doktora</td></tr></tbody></table>"
    )
    assert page.table_rows == [
        ["Ünvan", "Kadro", "Öğrenim"],
        ["Profesör", "1", "Doktora"],
    ]
    assert memurjet._extract_position_table_details(page.table_rows) == [
        {
            "position": "Profesör",
            "vacancy_count": 1,
            "education_levels": "Doktora",
        }
    ]


def test_html_position_table_preserves_all_sixteen_rows():
    rows = [["Ünvan", "Kadro", "Öğrenim"]]
    rows.extend([[f"Unvan {index}", str(index), "Lisans"] for index in range(1, 17)])
    details = memurjet._extract_position_table_details(rows)
    assert len(details) == 16
    assert details[0]["position"] == "Unvan 1"
    assert details[-1]["vacancy_count"] == 16


def test_academic_titles_are_recognized_as_positions():
    assert memurjet._is_position_title("Profesör")
    assert memurjet._is_position_title("Doçent")
    assert memurjet._is_position_title("Araştırma Görevlisi")
